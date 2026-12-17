"""Background briefing jobs: in-process, one at a time, progress kept in memory.

Fine for a single API process. Jobs are lost on restart (the briefings themselves are in Mongo).
"""

import threading
import time
import uuid
from collections import OrderedDict
from collections.abc import Callable
from concurrent.futures import Executor, ThreadPoolExecutor
from typing import Literal

from pydantic import BaseModel, Field

from .models import Briefing

Status = Literal["queued", "running", "done", "error"]
Stage = Literal["queued", "collect", "embed", "group", "write", "save", "done"]

# Rough share of the total time each stage starts at; "write" fills the range up to "save".
_STAGE_START = {"queued": 0, "collect": 3, "embed": 8, "group": 22, "write": 30, "save": 95, "done": 100}


class Job(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    status: Status = "queued"
    stage: Stage = "queued"
    percent: int = 0
    articles: int = 0
    events_done: int = 0
    events_total: int = 0
    briefing_id: str | None = None
    error: str | None = None
    created_at: float = Field(default_factory=time.time)
    started_at: float | None = None
    finished_at: float | None = None


def percent(stage: str, done: int = 0, total: int = 0) -> int:
    if stage == "write" and total:
        lo, hi = _STAGE_START["write"], _STAGE_START["save"]
        return lo + (hi - lo) * min(done, total) // total
    return _STAGE_START.get(stage, 0)


class JobRunner:
    def __init__(self, executor: Executor | None = None, keep: int = 50):
        self._pool = executor or ThreadPoolExecutor(max_workers=1, thread_name_prefix="briefing")
        self._jobs: OrderedDict[str, Job] = OrderedDict()
        self._lock = threading.Lock()
        self._keep = keep

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            j = self._jobs.get(job_id)
            return j.model_copy() if j else None

    def _update(self, job_id: str, **kw) -> None:
        with self._lock:
            j = self._jobs[job_id]
            for k, v in kw.items():
                setattr(j, k, v)

    def submit(
        self,
        work: Callable[[Callable[[str, dict], None]], Briefing],
        on_done: Callable[[Briefing], None] | None = None,
    ) -> Job:
        """work(progress) builds the briefing; on_done runs after success (e.g. Web Push), errors there are ignored."""
        job = Job()
        with self._lock:
            self._jobs[job.id] = job
            while len(self._jobs) > self._keep:
                self._jobs.popitem(last=False)

        def progress(stage: str, info: dict) -> None:
            done, total = info.get("done", 0), info.get("total", 0)
            self._update(
                job.id, stage=stage, percent=percent(stage, done, total),
                articles=info.get("articles", 0), events_done=done, events_total=total,
            )

        def run() -> None:
            self._update(job.id, status="running", started_at=time.time())
            try:
                b = work(progress)
            except Exception as exc:
                self._update(job.id, status="error", error=str(exc) or type(exc).__name__, finished_at=time.time())
                return
            self._update(job.id, status="done", stage="done", percent=100, briefing_id=b.id, finished_at=time.time())
            if on_done:
                try:
                    on_done(b)
                except Exception:  # notification is best effort
                    pass

        self._pool.submit(run)
        return job.model_copy()
