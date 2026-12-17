import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import EventImage from "../components/EventImage";
import { Empty, Loading } from "../components/Status";
import { refreshFollows, useFollows } from "../lib/follows";
import { fmtDateTime, fmtTime } from "../lib/format";
import Page, { Title } from "./Page";

export default function Following() {
  const { follows, unfollow, markSeen } = useFollows();
  const [checking, setChecking] = useState(false);
  const [note, setNote] = useState<string>();

  const check = async () => {
    setChecking(true);
    setNote(undefined);
    try {
      const r = await api.checkFollows();
      await refreshFollows();
      setNote(r.new_articles ? `${r.new_articles} νέα άρθρα σε ${r.stories_updated} ειδήσεις` : "Καμία νέα εξέλιξη");
    } catch (e) {
      setNote((e as Error).message);
    } finally {
      setChecking(false);
    }
  };

  return (
    <Page>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="tech-label">Νέες εξελίξεις σε ειδήσεις που σε ενδιαφέρουν</div>
          <Title>Παρακολουθώ</Title>
        </div>
        <div className="flex items-center gap-3">
          {note && <span className="fade-in font-mono text-xs text-ink-muted">{note}</span>}
          <button className="btn-primary" onClick={check} disabled={checking || !follows?.length} title={follows?.length ? undefined : "Δεν παρακολουθείς καμία είδηση"}>
            {checking ? "Έλεγχος πηγών…" : "Έλεγχος τώρα"}
          </button>
        </div>
      </header>

      {!follows && <Loading rows={3} />}
      {follows?.length === 0 && (
        <Empty>
          Δεν παρακολουθείς καμία είδηση. Πάτα «Παρακολούθηση» σε ένα γεγονός ενός <Link to="/briefings">briefing</Link>
          {" "}και θα σε ειδοποιούμε όταν τα μέσα γράψουν κάτι νέο γι' αυτό.
        </Empty>
      )}

      {follows?.map((f, i) => (
        <article key={f.id} className="card glow rise flex flex-col gap-4 p-6" style={{ "--i": i } as React.CSSProperties}>
          <div className="flex flex-wrap items-start gap-5">
            <EventImage photos={f.image_url ? [{ image_url: f.image_url }] : []} topicId={f.topic_id ?? ""} size="thumb" />
            <div className="flex min-w-0 flex-[1_1_300px] flex-col gap-1.5">
              <div className="tech-label flex flex-wrap items-center gap-2">
                Από {fmtDateTime(f.created_at)} · Έλεγχος {fmtTime(f.last_checked_at)}
                {f.unseen > 0 && <span className="pill bg-accent text-bg">{f.unseen} νέα</span>}
              </div>
              <h2 className="m-0 text-lg font-semibold text-ink-strong">{f.title}</h2>
              <p className="m-0 line-clamp-2 text-sm text-ink-soft">{f.summary}</p>
              <div className="mt-1 flex flex-wrap gap-3 text-sm">
                <Link to={`/briefings/${f.briefing_id}`}>Αρχικό briefing</Link>
                {f.unseen > 0 && <button className="text-link hover:text-link-hover" onClick={() => markSeen(f.id)}>Σήμανση ως διαβασμένα</button>}
                <button className="text-ink-muted hover:text-high" onClick={() => unfollow(f.id)}>Διακοπή παρακολούθησης</button>
              </div>
            </div>
          </div>
          {f.updates.length > 0 ? (
            <ol className="relative m-0 ml-2 flex list-none flex-col gap-3 border-l border-line-strong p-0 pl-6 pt-1" aria-label="Χρονολόγιο εξελίξεων">
              {[...f.updates].reverse().map((u, k) => (
                <li key={u.article_id} className="rise relative flex items-start gap-3 text-sm" style={{ "--i": k } as React.CSSProperties}>
                  <span className={`absolute top-1.5 -left-[31px] size-3 rounded-full border-2 border-card ${u.seen ? "bg-line-strong" : "bg-accent shadow-[0_0_10px_color-mix(in_oklab,var(--color-accent)_100%,transparent)]"}`} aria-hidden />
                  {u.image_url && <img src={u.image_url} alt="" loading="lazy" referrerPolicy="no-referrer" className="h-12 w-[72px] shrink-0 rounded-md object-cover" onError={(e) => e.currentTarget.remove()} />}
                  <span className="min-w-0">
                    <span className="block font-mono text-xs text-ink-muted">
                      {fmtDateTime(u.published_at)}{!u.seen && <span className="ml-2 text-accent">ΝΕΟ</span>}
                    </span>
                    <strong>{u.source_name}</strong> · <a href={u.url} target="_blank" rel="noopener noreferrer">{u.title}</a>
                  </span>
                </li>
              ))}
            </ol>
          ) : (
            <p className="m-0 border-t border-line pt-3 font-mono text-xs text-ink-muted">Καμία νέα εξέλιξη ακόμα.</p>
          )}
        </article>
      ))}
    </Page>
  );
}
