"""Optional local cross-encoder reranking for search and Q&A (e.g. BAAI/bge-reranker-v2-m3)."""

import logging
import threading
from typing import Protocol

from .config import Settings

log = logging.getLogger(__name__)


class Reranker(Protocol):
    name: str

    def score(self, query: str, passages: list[str]) -> list[float]:
        """Relevance of each passage to the query, 0..1 (higher is more relevant)."""
        ...


class CrossEncoderReranker:
    """sentence-transformers CrossEncoder; picks CUDA/MPS/CPU itself and runs offline once cached."""

    def __init__(self, model_name: str, max_length: int = 512, batch_size: int = 16):
        from sentence_transformers import CrossEncoder

        self.name = model_name
        self.batch_size = batch_size
        # Single-label rerankers get a sigmoid by default, so scores are 0..1 and RERANK_MIN_SCORE is a stable cut
        self._model = CrossEncoder(model_name, max_length=max_length)

    def score(self, query: str, passages: list[str]) -> list[float]:
        if not passages:
            return []
        out = self._model.predict([(query, p) for p in passages], batch_size=self.batch_size, show_progress_bar=False)
        return [float(x) for x in out]


_lock = threading.Lock()
_cache: dict[str, Reranker | None] = {}


def get_reranker(cfg: Settings) -> Reranker | None:
    """Lazy-load the configured reranker once. None when disabled or when the model can't be loaded,
    so search falls back to hybrid ranking instead of failing."""
    if not cfg.rerank_enabled:
        return None
    with _lock:
        if cfg.rerank_model not in _cache:
            try:
                _cache[cfg.rerank_model] = CrossEncoderReranker(cfg.rerank_model)
                log.info("reranker loaded: %s", cfg.rerank_model)
            except Exception as exc:  # missing torch/model, offline without cache, OOM...
                log.warning("reranker %s unavailable, using hybrid ranking: %s", cfg.rerank_model, exc)
                _cache[cfg.rerank_model] = None
        return _cache[cfg.rerank_model]


def passage(title: str, body: str, chars: int = 1500) -> str:
    return f"{title}\n{body[:chars]}"
