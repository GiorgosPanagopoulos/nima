from typing import Literal, Protocol

import numpy as np


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str], kind: Literal["query", "passage"]) -> np.ndarray: ...


class E5Embedder:
    """Local multilingual embeddings, runs offline once the model is cached."""

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer

        self.name = model_name
        self._model = SentenceTransformer(model_name)

    def embed(self, texts: list[str], kind: Literal["query", "passage"]) -> np.ndarray:
        # e5 models expect these prefixes
        return self._model.encode(
            [f"{kind}: {t}" for t in texts], normalize_embeddings=True, batch_size=32
        ).astype(np.float32)
