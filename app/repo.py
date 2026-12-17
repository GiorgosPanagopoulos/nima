from datetime import datetime

from pymongo import DESCENDING, MongoClient, UpdateOne

from .auth import LOCAL_USER, User
from .models import COVER_FIELDS, Article, Briefing, FollowedStory, Preferences, PushSubscription, briefing_cover

def _owner(user_id: str) -> dict:
    # documents written before accounts have no user_id and belong to the local profile
    return {"user_id": {"$in": [user_id, None]}} if user_id == LOCAL_USER else {"user_id": user_id}


class MongoRepo:
    def __init__(self, uri: str, db: str):
        self.db = MongoClient(uri, tz_aware=True)[db]
        self.db.articles.create_index([("published_at", DESCENDING)])
        self.db.briefings.create_index([("created_at", DESCENDING)])
        self.db.briefings.create_index([("user_id", 1), ("created_at", DESCENDING)])
        self.db.users.create_index("email", unique=True)
        self.db.follows.create_index("user_id")
        self.db.push_subscriptions.create_index("user_id")
        # TTL indexes: expired sessions and login links are removed by MongoDB itself
        self.db.sessions.create_index("expires_at", expireAfterSeconds=0)
        self.db.sessions.create_index("user_id")
        self.db.login_tokens.create_index("expires_at", expireAfterSeconds=0)
        self.db.login_tokens.create_index("email")

    def upsert_articles(self, arts: list[Article]) -> int:
        if not arts:
            return 0
        ops = []
        for a in arts:
            doc = a.to_doc()
            _id = doc.pop("_id")
            ops.append(UpdateOne({"_id": _id}, {"$setOnInsert": doc}, upsert=True))
        return self.db.articles.bulk_write(ops, ordered=False).upserted_count

    def articles_since(self, since: datetime) -> list[Article]:
        cur = self.db.articles.find({"published_at": {"$gte": since}}).sort("published_at", 1)
        return [Article.from_doc(d) for d in cur]

    def set_embeddings(self, items: dict[str, list[float]]) -> None:
        if items:
            self.db.articles.bulk_write(
                [UpdateOne({"_id": k}, {"$set": {"embedding": v}}) for k, v in items.items()], ordered=False
            )

    def save_briefing(self, b: Briefing) -> None:
        self.db.briefings.replace_one({"_id": b.id}, b.to_doc(), upsert=True)

    def get_briefing(self, briefing_id: str, user_id: str | None = None) -> Briefing | None:
        """user_id: only if that user owns it (None: any owner, for internal callers)."""
        d = self.db.briefings.find_one({"_id": briefing_id, **(_owner(user_id) if user_id else {})})
        return Briefing.from_doc(d) if d else None

    def list_briefings(self, limit: int = 50, user_id: str | None = None) -> list[dict]:
        fields = dict.fromkeys(("title", "created_at", "stats", "type", *COVER_FIELDS), 1)
        q = _owner(user_id) if user_id else {}
        cur = self.db.briefings.find(q, fields).sort("created_at", -1).limit(limit)
        return [
            {"id": d.pop("_id"), "cover": briefing_cover(d.pop("sections", [])), **d}
            for d in cur
        ]

    def delete_briefings(self, ids: list[str], user_id: str) -> int:
        return self.db.briefings.delete_many({"_id": {"$in": ids}, **_owner(user_id)}).deleted_count

    def get_preferences(self, user_id: str = LOCAL_USER) -> Preferences:
        d = self.db.preferences.find_one({"_id": user_id}) or {}
        d.pop("_id", None)
        d.pop("last_digest_slot", None)
        return Preferences.model_validate(d)

    def save_preferences(self, p: Preferences, user_id: str = LOCAL_USER) -> None:
        self.db.preferences.update_one({"_id": user_id}, {"$set": p.model_dump()}, upsert=True)

    def preference_owners(self) -> list[str]:
        return [d["_id"] for d in self.db.preferences.find({}, {"_id": 1})]

    def claim_digest_slot(self, slot: str, user_id: str = LOCAL_USER) -> bool:
        """Atomically mark a schedule slot as sent; False if another run already claimed it."""
        r = self.db.preferences.update_one(
            {"_id": user_id, "last_digest_slot": {"$ne": slot}}, {"$set": {"last_digest_slot": slot}}, upsert=False
        )
        if r.matched_count:
            return True
        # no prefs doc yet
        if not self.db.preferences.find_one({"_id": user_id}):
            self.db.preferences.insert_one({"_id": user_id, "last_digest_slot": slot})
            return True
        return False

    def get_articles(self, ids: list[str]) -> list[Article]:
        return [Article.from_doc(d) for d in self.db.articles.find({"_id": {"$in": ids}})]

    def list_follows(self, user_id: str | None = None) -> list[FollowedStory]:
        """One user's followed stories, or everyone's (None) for the background matcher."""
        q = _owner(user_id) if user_id else {}
        return [FollowedStory.from_doc(d) for d in self.db.follows.find(q).sort("created_at", -1)]

    def get_follow(self, follow_id: str) -> FollowedStory | None:
        d = self.db.follows.find_one({"_id": follow_id})
        return FollowedStory.from_doc(d) if d else None

    def save_follow(self, f: FollowedStory) -> None:
        self.db.follows.replace_one({"_id": f.id}, f.to_doc(), upsert=True)

    def delete_follow(self, follow_id: str) -> bool:
        return self.db.follows.delete_one({"_id": follow_id}).deleted_count > 0

    def save_push(self, sub: PushSubscription, user_id: str = LOCAL_USER) -> None:
        doc = {"_id": sub.id, **sub.model_dump(), "user_id": user_id}
        self.db.push_subscriptions.replace_one({"_id": sub.id}, doc, upsert=True)

    def list_push(self, user_id: str | None = None) -> list[PushSubscription]:
        q = _owner(user_id) if user_id else {}
        return [PushSubscription.model_validate(d) for d in self.db.push_subscriptions.find(q)]

    def push_owner(self, sub_id: str) -> str | None:
        d = self.db.push_subscriptions.find_one({"_id": sub_id}, {"user_id": 1})
        return (d.get("user_id") or LOCAL_USER) if d else None

    def delete_push(self, sub_id: str) -> bool:
        return self.db.push_subscriptions.delete_one({"_id": sub_id}).deleted_count > 0

    # ---- accounts ----

    def get_user(self, user_id: str) -> User | None:
        d = self.db.users.find_one({"_id": user_id})
        return User.model_validate({**d, "id": d["_id"]}) if d else None

    def get_user_by_email(self, email: str) -> User | None:
        d = self.db.users.find_one({"email": email})
        return User.model_validate({**d, "id": d["_id"]}) if d else None

    def save_user(self, u: User) -> None:
        d = u.model_dump()
        self.db.users.replace_one({"_id": d.pop("id")}, d, upsert=True)

    def delete_user(self, user_id: str) -> None:
        self.db.users.delete_one({"_id": user_id})
        self.db.sessions.delete_many({"user_id": user_id})

    def delete_user_data(self, user_id: str) -> None:
        self.db.preferences.delete_one({"_id": user_id})
        self.db.follows.delete_many({"user_id": user_id})
        self.db.push_subscriptions.delete_many({"user_id": user_id})
        self.db.briefings.delete_many({"user_id": user_id})

    def reassign_user_data(self, src: str, dst: str) -> dict:
        """Move the local profile's data to an account (first switch to accounts)."""
        prefs = self.db.preferences.find_one({"_id": src})
        if prefs:
            prefs["_id"] = dst
            self.db.preferences.replace_one({"_id": dst}, prefs, upsert=True)
            self.db.preferences.delete_one({"_id": src})
        f = self.db.follows.update_many(_owner(src), {"$set": {"user_id": dst}}).modified_count
        p = self.db.push_subscriptions.update_many(_owner(src), {"$set": {"user_id": dst}}).modified_count
        b = self.db.briefings.update_many(_owner(src), {"$set": {"user_id": dst}}).modified_count
        return {"preferences": bool(prefs), "follows": f, "push_subscriptions": p, "briefings": b}

    def save_login_token(self, h: str, email: str, created_at: datetime, expires_at: datetime) -> None:
        self.db.login_tokens.insert_one({"_id": h, "email": email, "created_at": created_at, "expires_at": expires_at})

    def pop_login_token(self, h: str) -> dict | None:
        return self.db.login_tokens.find_one_and_delete({"_id": h})

    def login_tokens_since(self, email: str, since: datetime) -> list[datetime]:
        return [d["created_at"] for d in self.db.login_tokens.find({"email": email, "created_at": {"$gte": since}})]

    def save_session(self, doc: dict) -> None:
        self.db.sessions.insert_one(doc)

    def get_session(self, h: str) -> dict | None:
        return self.db.sessions.find_one({"_id": h})

    def update_session(self, h: str, fields: dict) -> None:
        self.db.sessions.update_one({"_id": h}, {"$set": fields})

    def delete_session(self, h: str) -> None:
        self.db.sessions.delete_one({"_id": h})
