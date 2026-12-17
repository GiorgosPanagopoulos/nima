import argparse
import json
import logging
import sys
from pathlib import Path

from .config import load_sources, settings


def cmd_check_sources(_):
    from .ingest import fetch_source

    ok = True
    for s in load_sources():
        try:
            arts = fetch_source(s)
            full = sum(1 for a in arts if a.content)
            print(f"OK   {s.id:<14} {len(arts):>3} items, {full} with full text  {s.feed_url}")
            ok &= bool(arts)
        except Exception as exc:
            ok = False
            print(f"FAIL {s.id:<14} {exc}  {s.feed_url}")
    sys.exit(0 if ok else 1)


def cmd_ingest(_):
    from .ingest import run_ingest
    from .repo import MongoRepo

    print(json.dumps(run_ingest(load_sources(), MongoRepo(settings.mongo_uri, settings.mongo_db)), indent=2))


def cmd_brief(args):
    from .briefing import generate_briefing
    from .config import load_topics
    from .embed import E5Embedder
    from .llm import make_provider
    from .render import render_html
    from .repo import MongoRepo

    b = generate_briefing(
        MongoRepo(settings.mongo_uri, settings.mongo_db),
        make_provider(settings),
        E5Embedder(settings.embedding_model),
        load_topics(),
        hours=args.hours,
        topic_ids=args.topics.split(",") if args.topics else None,
    )
    out = Path(args.html or f"briefing-{b.id[:8]}.html")
    out.write_text(render_html(b, settings.timezone), encoding="utf-8")
    print(f"{b.title}: {b.stats.events_count} events, {b.stats.articles_count} articles -> {out}")
    for e in b.errors:
        print("  error:", e)


def cmd_inspect(args):
    """Show clusters and topic hits without calling the LLM, for threshold tuning."""
    from datetime import datetime, timedelta, timezone

    import numpy as np

    from .briefing import ensure_embeddings
    from .cluster import (
        topic_evidence,
        cluster_events,
        cluster_topics,
        home_or_world,
        effective_event_threshold,
        independent_count,
        origin_groups,
        topic_text,
    )
    from .config import load_topics
    from .embed import E5Embedder
    from .repo import MongoRepo

    repo = MongoRepo(settings.mongo_uri, settings.mongo_db)
    emb = E5Embedder(settings.embedding_model)
    arts = repo.articles_since(datetime.now(timezone.utc) - timedelta(hours=args.hours))
    if not arts:
        print("no articles")
        return
    ensure_embeddings(repo, emb, arts)
    vecs = np.asarray([a.embedding for a in arts], dtype=np.float32)
    topics = load_topics()
    tvecs = emb.embed([topic_text(t) for t in topics], "query")
    from .config import load_sources

    src_topics = {s.id: s.topics for s in load_sources() if s.topics}
    hits, _ = topic_evidence(
        arts, vecs, topics, tvecs, settings.topic_threshold, settings.topic_margin, settings.topic_gap, src_topics
    )
    langs = {s.id: s.lang for s in load_sources()}
    fallback = home_or_world(hits, [langs.get(a.source_id, "el") == "el" for a in arts], *settings.topic_fallback)
    thr = effective_event_threshold(vecs, settings.event_threshold)

    # similarity distributions, to calibrate thresholds for the embedding model in use
    n = len(arts)
    pair = (vecs @ vecs.T)[np.triu_indices(n, 1)]
    if pair.size:
        q = np.percentile(pair, [50, 90, 99])
        print(f"article pairs: median {q[0]:.3f}  p90 {q[1]:.3f}  p99 {q[2]:.3f}  max {pair.max():.3f}")
    tsims = np.sort(vecs @ tvecs.T, axis=1)
    print(f"article-topic: best median {np.median(tsims[:, -1]):.3f}  2nd {np.median(tsims[:, -2]):.3f}  "
          f"mean {tsims.mean():.3f}")
    print(f"event threshold {thr:.3f} (configured {settings.event_threshold})\n")

    clusters = sorted(
        cluster_events(arts, vecs, thr, same_source_penalty=settings.event_same_source_penalty), key=len, reverse=True
    )
    ev_topics = [
        cluster_topics(idx, hits, settings.topic_min_share, fallback=fallback)
        for idx in clusters
    ]
    multi = [t for idx, t in zip(clusters, ev_topics) if len(idx) > 1]
    print(f"{n} articles, {len(clusters)} clusters, {sum(1 for h in hits if not h)} articles without topic, "
          f"{sum(1 for t in multi if not t)} of {len(multi)} multi-article events without topic\n")
    for idx, ev_t in list(zip(clusters, ev_topics))[: args.top]:
        group = [arts[i] for i in idx]
        ind = independent_count(group, origin_groups(group, settings.near_dup_jaccard))
        tids = sorted(ev_t)
        sub = vecs[idx] @ vecs[idx].T
        mean = (sub.sum() - len(idx)) / max(len(idx) * (len(idx) - 1), 1)
        print(f"[{len(idx)} articles, {ind} independent, mean sim {mean:.3f}] topics={tids}")
        for i, a in zip(idx[:6], group[:6]):
            print(f"   {a.source_name:<14} {a.title[:80]}  {sorted(hits[i])}")
        print()


def _digest_job():
    from .config import load_topics
    from .digest import run_digest
    from .embed import E5Embedder
    from .llm import make_provider
    from .mailer import smtp_sender
    from .repo import MongoRepo

    repo = MongoRepo(settings.mongo_uri, settings.mongo_db)
    from .mailer import EmailNotConfigured
    from .push import maybe_sender

    try:
        send = smtp_sender(settings)
    except EmailNotConfigured:
        send = None
    return repo, lambda user_id: run_digest(
        repo, make_provider(settings), E5Embedder(settings.embedding_model), load_topics(), load_sources(),
        settings, send, push=maybe_sender(settings), user_id=user_id,
    )


def cmd_digest(_):
    """Ingest, build every user's email briefing and send it now (for cron/launchd)."""
    from .auth import LOCAL_USER

    repo, job = _digest_job()
    for uid in repo.preference_owners() or [LOCAL_USER]:
        print(json.dumps({"user": uid, **job(uid)}, ensure_ascii=False, default=str))


def cmd_auth_claim(args):
    """Move the local profile (preferences, follows, push) to an account, when switching accounts on."""
    import uuid
    from datetime import datetime, timezone

    from .auth import LOCAL_USER, User, normalize_email
    from .repo import MongoRepo

    repo = MongoRepo(settings.mongo_uri, settings.mongo_db)
    email = normalize_email(args.email)
    user = repo.get_user_by_email(email)
    if user is None:
        user = User(id=uuid.uuid4().hex, email=email, created_at=datetime.now(timezone.utc))
        repo.save_user(user)
    print(json.dumps({"user": email, **repo.reassign_user_data(LOCAL_USER, user.id)}))


def cmd_scheduler(_):
    """Long-running: send email briefings at the times set in preferences."""
    from .digest import Scheduler

    from .embed import E5Embedder
    from .follow import check_follows, notify_follows, push_follows
    from .push import maybe_sender
    from .ingest import run_ingest
    from .mailer import EmailNotConfigured, smtp_sender

    repo, job = _digest_job()
    emb = E5Embedder(settings.embedding_model)

    def follow_job():
        run_ingest(load_sources(), repo)
        found = check_follows(repo, emb, settings)
        try:
            send = smtp_sender(settings)
        except EmailNotConfigured:
            send = None
        notify_follows(repo, found, settings, send)
        push_follows(repo, found, maybe_sender(settings))
        return {"stories_updated": len(found)}

    print("scheduler running, Ctrl+C to stop")
    Scheduler(lambda: job, repo, settings, follow_job=follow_job).run_forever()


def cmd_rerank_eval(args):
    """Hybrid vs cross-encoder ranking for one question, without calling the LLM."""
    from .ask import compare_rankings
    from .embed import E5Embedder
    from .repo import MongoRepo
    from .rerank import CrossEncoderReranker

    cfg = settings.model_copy(update={k: v for k, v in {
        "rerank_candidates": args.candidates, "rerank_min_score": args.min_score}.items() if v is not None})
    rows = compare_rankings(
        MongoRepo(cfg.mongo_uri, cfg.mongo_db), E5Embedder(cfg.embedding_model),
        CrossEncoderReranker(args.model or cfg.rerank_model), args.question, hours=args.hours, cfg=cfg,
    )
    if not rows:
        print("no articles")
        return
    k = cfg.ask_top_k
    print(f"{len(rows)} candidates, top {k} go to the LLM, cut at rerank {cfg.rerank_min_score}\n")
    print(f"{'new':>4} {'old':>4} {'rerank':>7} {'hybrid':>7}  source          title")
    for r in rows:
        new = f"{r.rerank_rank}" if r.rerank_rank else "cut"
        old = f"{r.hybrid_rank}" + ("" if r.hybrid_ok else "x")
        mark = "*" if r.rerank_rank and r.rerank_rank <= k else " "
        print(f"{new:>4} {old:>4} {r.rerank:7.3f} {r.hybrid:7.3f} {mark}{r.article.source_name[:14]:<15} {r.article.title[:90]}")
    before = {r.article.id for r in sorted((r for r in rows if r.hybrid_ok), key=lambda r: r.hybrid_rank)[:k]}
    after = {r.article.id for r in rows if r.rerank_rank and r.rerank_rank <= k}
    print(f"\ntop {k}: kept {len(before & after)}, dropped {len(before - after)}, new {len(after - before)}"
          f"; hybrid returned {sum(r.hybrid_ok for r in rows)}, reranker keeps {sum(1 for r in rows if r.rerank_rank)}")
    print("old: hybrid rank, x = would be hidden by the hybrid gate; * = sent to the LLM")


def cmd_vapid_keys(_):
    """Print a new VAPID key pair for Web Push; paste into .env."""
    from .push import generate_vapid_keys

    pub, priv = generate_vapid_keys()
    print(f"VAPID_PUBLIC_KEY={pub}\nVAPID_PRIVATE_KEY={priv}\nVAPID_SUBJECT=mailto:you@example.com")


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    p = argparse.ArgumentParser(prog="nima")
    sub = p.add_subparsers(required=True)
    sub.add_parser("check-sources").set_defaults(fn=cmd_check_sources)
    sub.add_parser("ingest").set_defaults(fn=cmd_ingest)
    b = sub.add_parser("brief")
    b.add_argument("--hours", type=int, default=24)
    b.add_argument("--topics", help="comma-separated topic ids")
    b.add_argument("--html", help="output file")
    b.set_defaults(fn=cmd_brief)
    i = sub.add_parser("inspect")
    i.add_argument("--hours", type=int, default=24)
    i.add_argument("--top", type=int, default=20)
    i.set_defaults(fn=cmd_inspect)
    r = sub.add_parser("rerank-eval", help="compare hybrid and cross-encoder ranking for a question")
    r.add_argument("question")
    r.add_argument("--hours", type=int, default=168)
    r.add_argument("--candidates", type=int)
    r.add_argument("--min-score", type=float)
    r.add_argument("--model", help="reranker model (default RERANK_MODEL)")
    r.set_defaults(fn=cmd_rerank_eval)
    sub.add_parser("digest").set_defaults(fn=cmd_digest)
    sub.add_parser("scheduler").set_defaults(fn=cmd_scheduler)
    sub.add_parser("vapid-keys").set_defaults(fn=cmd_vapid_keys)
    a = sub.add_parser("auth-claim", help="give the local profile's data to an account")
    a.add_argument("email")
    a.set_defaults(fn=cmd_auth_claim)
    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
