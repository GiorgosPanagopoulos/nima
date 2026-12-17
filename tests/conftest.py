import hashlib
import re
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from app.config import Settings
from app.models import Article, briefing_cover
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
        self.push = {}  # sub id -> (user_id, sub)
        self.prefs = {}
        self.slots = set()
        self.users = {}
        self.sessions = {}
        self.login_tokens = {}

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

    @staticmethod
    def _owns(b, uid):
        return uid is None or b.user_id == uid or (b.user_id is None and uid == "default")

    def get_briefing(self, briefing_id, user_id=None):
        b = self.briefings.get(briefing_id)
        return b if b and self._owns(b, user_id) else None

    def list_briefings(self, limit=50, user_id=None):
        mine = [b for b in self.briefings.values() if self._owns(b, user_id)]
        return [{"id": b.id, "title": b.title, "created_at": b.created_at, "stats": b.stats.model_dump(), "type": b.type,
                 "cover": briefing_cover(b.model_dump()["sections"])}
                for b in sorted(mine, key=lambda b: b.created_at, reverse=True)[:limit]]

    def delete_briefings(self, ids, user_id):
        gone = [i for i in ids if i in self.briefings and self._owns(self.briefings[i], user_id)]
        for i in gone:
            del self.briefings[i]
        return len(gone)

    def save_push(self, sub, user_id="default"):
        self.push[sub.id] = (user_id, sub)

    def list_push(self, user_id=None):
        return [s for u, s in self.push.values() if user_id is None or u == user_id]

    def push_owner(self, sid):
        return self.push[sid][0] if sid in self.push else None

    def delete_push(self, sid):
        return self.push.pop(sid, None) is not None

    def get_articles(self, ids):
        return [self.arts[i].model_copy() for i in ids if i in self.arts]

    def list_follows(self, user_id=None):
        fs = [f for f in self.follows.values() if user_id is None or f.user_id == user_id]
        return [f.model_copy(deep=True) for f in sorted(fs, key=lambda f: f.created_at, reverse=True)]

    def get_follow(self, fid):
        f = self.follows.get(fid)
        return f.model_copy(deep=True) if f else None

    def save_follow(self, f):
        self.follows[f.id] = f.model_copy(deep=True)

    def delete_follow(self, fid):
        return self.follows.pop(fid, None) is not None

    def get_preferences(self, user_id="default"):
        from app.models import Preferences

        p = self.prefs.get(user_id)
        return p.model_copy(deep=True) if p else Preferences()

    def save_preferences(self, p, user_id="default"):
        self.prefs[user_id] = p.model_copy(deep=True)

    def preference_owners(self):
        return list(self.prefs)

    def claim_digest_slot(self, slot, user_id="default"):
        if (user_id, slot) in self.slots:
            return False
        self.slots.add((user_id, slot))
        return True

    # ---- accounts ----

    def get_user(self, uid):
        u = self.users.get(uid)
        return u.model_copy(deep=True) if u else None

    def get_user_by_email(self, email):
        return next((u.model_copy(deep=True) for u in self.users.values() if u.email == email), None)

    def save_user(self, u):
        self.users[u.id] = u.model_copy(deep=True)

    def delete_user(self, uid):
        self.users.pop(uid, None)
        self.sessions = {k: v for k, v in self.sessions.items() if v["user_id"] != uid}

    def delete_user_data(self, uid):
        self.prefs.pop(uid, None)
        self.follows = {k: f for k, f in self.follows.items() if f.user_id != uid}
        self.push = {k: v for k, v in self.push.items() if v[0] != uid}
        self.briefings = {k: b for k, b in self.briefings.items() if b.user_id != uid}

    def save_login_token(self, h, email, created_at, expires_at):
        self.login_tokens[h] = {"_id": h, "email": email, "created_at": created_at, "expires_at": expires_at}

    def pop_login_token(self, h):
        return self.login_tokens.pop(h, None)

    def login_tokens_since(self, email, since):
        return [d["created_at"] for d in self.login_tokens.values() if d["email"] == email and d["created_at"] >= since]

    def save_session(self, doc):
        self.sessions[doc["_id"]] = dict(doc)

    def get_session(self, h):
        d = self.sessions.get(h)
        return dict(d) if d else None

    def update_session(self, h, fields):
        self.sessions[h].update(fields)

    def delete_session(self, h):
        self.sessions.pop(h, None)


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
        auth_enabled=False,  # public_url is not localhost: accounts would be on in auto mode
    )
