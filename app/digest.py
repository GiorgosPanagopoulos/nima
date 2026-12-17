"""Scheduled email briefings: ingest, generate for the email topics, send."""

import logging
import threading
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .auth import LOCAL_USER
from .briefing import generate_briefing
from .config import Settings
from .ingest import run_ingest
from .mailer import Sender, build_message
from .models import Briefing, Preferences, Source, Topic

log = logging.getLogger(__name__)


def email_topic_ids(prefs: Preferences) -> list[str]:
    return prefs.email.topic_ids if prefs.email.topic_ids is not None else prefs.topic_ids


def should_send(b: Briefing, prefs: Preferences) -> bool:
    events = [e for s in b.sections for e in s.events]
    if not events:
        return False
    return not prefs.email.only_if_high or any(e.synthesis.importance == "high" for e in events)


def run_digest(
    repo, llm, embedder, topics: list[Topic], sources: list[Source], cfg: Settings, send: Sender | None,
    *, now: datetime | None = None, ingest: bool = True, fetch_image=None, push=None, user_id: str = LOCAL_USER,
) -> dict:
    """Build one user's scheduled briefing and deliver it by email (send) and/or Web Push (push)."""
    from .push import broadcast, payload

    prefs = repo.get_preferences(user_id)
    want_email = bool(send and prefs.email.recipients)
    want_push = bool(push and prefs.push.briefings and repo.list_push(user_id))
    if not (want_email or want_push):
        return {"sent": False, "reason": "no recipients"}
    if ingest:
        run_ingest(sources, repo)
    b = generate_briefing(
        repo, llm, embedder, topics, hours=prefs.email.hours, topic_ids=email_topic_ids(prefs),
        now=now, cfg=cfg, kind="scheduled", fetch_image=fetch_image, user_id=user_id,
    )
    if not should_send(b, prefs):
        return {"sent": False, "reason": "nothing to report", "briefing_id": b.id}
    out = {"sent": True, "briefing_id": b.id, "recipients": 0}
    if want_email:
        send(build_message(b, prefs.email.recipients, cfg))
        out["recipients"] = len(prefs.email.recipients)
    if want_push:
        events = [e for sec in b.sections for e in sec.events]
        top = max(events, key=lambda e: (e.synthesis.importance == "high", e.independent_sources))
        out["push"] = broadcast(repo, push, payload(
            # event title is AI-written: disclose it (AI Act Art. 50)
            b.title, f"{len(events)} γεγονότα · {top.synthesis.title} · Σύνοψη ΤΝ", f"/briefings/{b.id}", tag="briefing"),
            user_id=user_id)
    return out


def due_slot(now: datetime, times: list[str], tz: str) -> str | None:
    """The slot key ("2026-12-14 08:00") if local time matches a scheduled HH:MM, within the same minute."""
    local = now.astimezone(ZoneInfo(tz))
    hhmm = f"{local:%H:%M}"
    return f"{local:%Y-%m-%d} {hhmm}" if hhmm in times else None


class Scheduler:
    """Checks every 20s; one send per slot, guarded in the DB so restarts or two processes don't double-send."""

    def __init__(self, make_job, repo, cfg: Settings, interval: float = 20, follow_job=None):
        self.make_job, self.repo, self.cfg, self.interval = make_job, repo, cfg, interval
        self.follow_job = follow_job  # ingest + match followed stories, every follow_check_minutes
        self._last_follow: datetime | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def tick_follows(self, now: datetime | None = None) -> dict | None:
        now = now or datetime.now(timezone.utc)
        if not self.follow_job:
            return None
        if self._last_follow and now - self._last_follow < timedelta(minutes=self.cfg.follow_check_minutes):
            return None
        self._last_follow = now
        try:
            return self.follow_job()
        except Exception:
            log.exception("follow check failed")
            return None

    def tick(self, now: datetime | None = None) -> dict | None:
        """Run every user's due digest. Returns the last result (None if nothing was due)."""
        self.tick_follows(now)
        now = now or datetime.now(timezone.utc)
        out = None
        for uid in self.repo.preference_owners():
            prefs = self.repo.get_preferences(uid)
            if not prefs.email.enabled:
                continue
            slot = due_slot(now, prefs.email.times, self.cfg.timezone)
            if not slot or not self.repo.claim_digest_slot(slot, uid):
                continue
            log.info("email digest for slot %s", slot)
            try:
                out = self.make_job()(uid)
            except Exception:
                log.exception("email digest failed for slot %s", slot)
                out = {"sent": False, "reason": "error"}
        return out

    def run_forever(self) -> None:
        while not self._stop.is_set():
            self.tick()
            self._stop.wait(self.interval)

    def start(self) -> None:
        self._thread = threading.Thread(target=self.run_forever, name="nima-scheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
