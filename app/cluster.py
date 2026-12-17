import re
from datetime import timedelta

import numpy as np

from .models import Article, Topic
from .text import fold, jaccard, shingles


def topic_text(t: Topic) -> str:
    return f"{t.name}. {t.description} {' '.join(t.keywords)}"


def _kw_pattern(kw: str) -> re.Pattern:
    # short keywords (ΕΕ, AI) and keywords ending in "!" (Βουλή!) match a whole word;
    # longer ones act as stems (τουρκ -> τουρκια, τουρκικη)
    whole = kw.endswith("!") or len(kw) <= 3
    k = re.escape(fold(kw.rstrip("!")))
    return re.compile(rf"\b{k}\b" if whole else rf"\b{k}")


def _unit(m: np.ndarray) -> np.ndarray:
    m = np.asarray(m, dtype=np.float32)
    return m / np.maximum(np.linalg.norm(m, axis=-1, keepdims=True), 1e-9)


def assign_topics(
    articles: list[Article],
    vecs: np.ndarray,
    topics: list[Topic],
    topic_vecs: np.ndarray,
    threshold: float,
    margin: float = 0.03,
    gap: float = 0.015,
    source_topics: dict[str, list[str]] | None = None,
) -> list[list[str]]:
    """Topics each article really belongs to.

    e5 query-passage cosines are compressed (unrelated ~0.75-0.80, related ~0.82-0.88), so an
    absolute cut alone lets everything through. A match needs one of:
    - a keyword in the title, unless the embedding scores the topic below the article's average,
    - two distinct keywords in the body, or one keyword plus an embedding score `margin` above the article's mean,
    - embedding alone: the best topic, above threshold, `margin` above the article's mean topic score and
      `gap` above its second-best topic (real e5 data: best 0.827 vs 2nd 0.818 at the median, so a bare
      best-topic pick is mostly noise),
    - the feed itself is about the topic (Source.topics, e.g. world-news feeds -> international).
    match_all topics ("Γενικά") take part in nothing here; pass all topics, not only the selected ones,
    so that ranks are meaningful.
    """
    scored = [j for j, t in enumerate(topics) if not t.match_all]
    if not scored:
        return [[] for _ in articles]
    sims = _unit(vecs) @ _unit(topic_vecs[scored]).T
    pats = {t.id: [_kw_pattern(k) for k in t.keywords] for t in topics}
    out = []
    for i, a in enumerate(articles):
        title, body = fold(a.title), fold(a.body[:1500])
        row = sims[i]
        order = np.argsort(-row)
        rank = {scored[j]: r for r, j in enumerate(order)}
        rel = row - row.mean()
        lead = float(row[order[0]] - row[order[1]]) if len(order) > 1 else 1.0
        fixed = set((source_topics or {}).get(a.source_id, []))
        hits = []
        for k, j in enumerate(scored):
            t = topics[j]
            # a stem can collide with an unrelated word (ασυλ- in ασυλία = immunity): a title keyword
            # counts only if the embedding does not put the topic below the article's average
            in_title = rel[k] >= 0 and any(p.search(title) for p in pats[t.id])
            in_body = sum(1 for p in pats[t.id] if p.search(body))
            by_emb = rank[j] == 0 and row[k] >= threshold and rel[k] >= margin and lead >= gap
            if t.id in fixed or in_title or in_body >= 2 or (in_body == 1 and rel[k] >= margin) or by_emb:
                hits.append(t.id)
        out.append(hits)
    return out


def cluster_topics(idx: list[int], art_topics: list[list[str]], min_share: float = 0.5) -> set[str]:
    """A cluster belongs to a topic only if at least `min_share` of its articles do.
    One stray article must not pull a whole event into a section."""
    if not idx:
        return set()
    counts: dict[str, int] = {}
    for i in idx:
        for t in art_topics[i]:
            counts[t] = counts.get(t, 0) + 1
    return {t for t, n in counts.items() if n / len(idx) >= min_share}


def effective_event_threshold(vecs: np.ndarray, base: float, k: float = 2.5, cap: float = 0.93) -> float:
    """Raise the event threshold when the batch's similarity baseline is high.

    Embedding models differ in how high unrelated texts score (e5-small ~0.80, larger models higher).
    Off-diagonal pairs are mostly unrelated, so mean + k*std sits above the unrelated bulk."""
    n = len(vecs)
    if n < 8:
        return base
    v = _unit(vecs)
    off = (v @ v.T)[~np.eye(n, dtype=bool)]
    return float(max(base, min(off.mean() + k * off.std(), cap)))


def cluster_events(
    articles: list[Article],
    vecs: np.ndarray,
    threshold: float,
    window: timedelta = timedelta(hours=48),
    min_link: float | None = None,
    same_source_penalty: float = 0.03,
) -> list[list[int]]:
    """Greedy average-linkage clustering in publication order. Returns lists of article indices.

    An article joins the cluster with the highest mean similarity to its members, if that mean
    reaches `threshold` and no member is below `min_link` (default threshold - 0.05).

    No centroids on purpose: with e5 any two news texts score ~0.8, and the centroid of k unrelated
    articles scores ρ·√k/√(1+(k-1)ρ) against another unrelated one (0.82 -> 0.88 at k=4), so a
    centroid cluster snowballs into a mix of unrelated stories.

    Pairs from the same outlet score `same_source_penalty` lower: outlets reuse title templates
    ("Συντάξεις Ιανουαρίου 2027: ...") that make different stories look alike. Real wire copies
    across outlets and true same-outlet follow-ups (~0.93+) still pass.
    """
    floor = threshold - 0.05 if min_link is None else min_link
    v = _unit(vecs)
    sims = v @ v.T
    if same_source_penalty:
        src = np.array([a.source_id for a in articles])
        sims = sims - same_source_penalty * (src[:, None] == src[None, :])
    order = sorted(range(len(articles)), key=lambda i: articles[i].published_at)
    clusters: list[list[int]] = []
    last = []
    for i in order:
        best, best_sim = -1, threshold
        for c, members in enumerate(clusters):
            if articles[i].published_at - last[c] > window:
                continue
            s = sims[i, members]
            if s.min() < floor:
                continue
            m = float(s.mean())
            if m >= best_sim:
                best, best_sim = c, m
        if best < 0:
            clusters.append([i])
            last.append(articles[i].published_at)
        else:
            clusters[best].append(i)
            last[best] = max(last[best], articles[i].published_at)
    return clusters


def origin_groups(articles: list[Article], jaccard_threshold: float) -> list[int]:
    """Group near-duplicate texts (wire copy, reposts). Returns a group label per article."""
    n = len(articles)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    sh = [shingles(a.body[:1500]) for a in articles]
    for i in range(n):
        for j in range(i + 1, n):
            if articles[i].content_hash == articles[j].content_hash or jaccard(sh[i], sh[j]) >= jaccard_threshold:
                parent[find(i)] = find(j)
    labels: dict[int, int] = {}
    return [labels.setdefault(find(i), len(labels)) for i in range(n)]


def independent_count(articles: list[Article], groups: list[int]) -> int:
    # 3 sites with the same wire text = 1; 2 pieces from the same site = 1
    return min(len(set(groups)), len({a.source_id for a in articles}))


def pick_representatives(articles: list[Article], groups: list[int], cap: int) -> list[int]:
    """One article per origin first (prefer longest body), then fill up to cap."""
    by_len = sorted(range(len(articles)), key=lambda i: len(articles[i].body), reverse=True)
    picked, seen = [], set()
    for i in by_len:
        if groups[i] not in seen:
            picked.append(i)
            seen.add(groups[i])
    for i in by_len:
        if i not in picked:
            picked.append(i)
    return sorted(picked[:cap], key=lambda i: articles[i].published_at)
