import hashlib
import re
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from app.config import Settings
from app.models import Article
from app.text import fold

NOW = datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc)


class FakeEmbedder:
    """Hashed bag of words: same words -> high cosine. Good enough to exercise the pipeline."""

    name = "fake-bow"

    def embed(self, texts, kind):
        out = np.zeros((len(texts), 512), dtype=np.float32)
        for r, t in enumerate(texts):
            for w in re.findall(r"\w+", fold(t)):
                out[r, int(hashlib.md5(w.encode()).hexdigest(), 16) % 512] += 1
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


class MemRepo:
    def __init__(self, arts=()):
        self.arts = {a.id: a for a in arts}
        self.briefings = {}
        self.follows = {}
        self.push = {}

    def upsert_articles(self, arts):
        new = [a for a in arts if a.id not in self.arts]
        self.arts.update({a.id: a for a in new})
        return len(new)

    def articles_since(self, since):
        return sorted((a.model_copy() for a in self.arts.values() if a.published_at >= since), key=lambda a: a.published_at)

    def set_embeddings(self, items):
        for k, v in items.items():
            self.arts[k].embedding = v

    def save_briefing(self, b):
        self.briefings[b.id] = b

    def get_briefing(self, briefing_id):
        return self.briefings.get(briefing_id)

    def list_briefings(self, limit=50):
        return [{"id": b.id, "title": b.title, "created_at": b.created_at, "stats": b.stats.model_dump(), "type": b.type}
                for b in sorted(self.briefings.values(), key=lambda b: b.created_at, reverse=True)[:limit]]

    prefs = None
    slots: set = set()

    def save_push(self, sub):
        self.push[sub.id] = sub

    def list_push(self):
        return list(self.push.values())

    def delete_push(self, sid):
        return self.push.pop(sid, None) is not None

    def get_articles(self, ids):
        return [self.arts[i].model_copy() for i in ids if i in self.arts]

    def list_follows(self):
        return [f.model_copy(deep=True) for f in sorted(self.follows.values(), key=lambda f: f.created_at, reverse=True)]

    def get_follow(self, fid):
        f = self.follows.get(fid)
        return f.model_copy(deep=True) if f else None

    def save_follow(self, f):
        self.follows[f.id] = f.model_copy(deep=True)

    def delete_follow(self, fid):
        return self.follows.pop(fid, None) is not None

    def get_preferences(self):
        from app.models import Preferences

        return self.prefs.model_copy(deep=True) if self.prefs else Preferences()

    def save_preferences(self, p):
        self.prefs = p

    def claim_digest_slot(self, slot):
        if slot in self.slots:
            return False
        self.slots = self.slots | {slot}
        return True


def make_article(i, source, title, body, minutes=0):
    return Article(
        id=f"id{i}",
        source_id=source,
        source_name=source.upper(),
        title=title,
        url=f"https://{source}.gr/a/{i}",
        summary=body,
        published_at=NOW - timedelta(minutes=minutes),
        collected_at=NOW,
        content_hash=hashlib.sha1(fold(title + body).encode()).hexdigest(),
    )


@pytest.fixture
def cfg():
    return Settings(
        topic_threshold=0.99,  # fake embedder: rely on keywords
        event_threshold=0.35,
        near_dup_jaccard=0.5,
        anthropic_api_key=None,
        social_sharing_enabled=True,
        og_image_fallback=False,  # tests pass fetch_image explicitly; never hit the network
        smtp_host="smtp.test",
        smtp_from="nima@test.gr",
        public_url="https://nima.test",
        follow_threshold=0.35,
    )
