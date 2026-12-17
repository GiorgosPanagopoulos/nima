from datetime import datetime

from pymongo import DESCENDING, MongoClient, UpdateOne

from .models import Article, Briefing, FollowedStory, Preferences, PushSubscription

PREFS_ID = "default"


class MongoRepo:
    def __init__(self, uri: str, db: str):
        self.db = MongoClient(uri, tz_aware=True)[db]
        self.db.articles.create_index([("published_at", DESCENDING)])
        self.db.briefings.create_index([("created_at", DESCENDING)])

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

    def get_briefing(self, briefing_id: str) -> Briefing | None:
        d = self.db.briefings.find_one({"_id": briefing_id})
        return Briefing.from_doc(d) if d else None

    def list_briefings(self, limit: int = 50) -> list[dict]:
        cur = self.db.briefings.find(
            {}, {"title": 1, "created_at": 1, "stats": 1, "type": 1}
        ).sort("created_at", -1).limit(limit)
        return [{**d, "id": d.pop("_id")} for d in cur]

    def get_preferences(self) -> Preferences:
        d = self.db.preferences.find_one({"_id": PREFS_ID}) or {}
        d.pop("_id", None)
        d.pop("last_digest_slot", None)
        return Preferences.model_validate(d)

    def save_preferences(self, p: Preferences) -> None:
        self.db.preferences.update_one({"_id": PREFS_ID}, {"$set": p.model_dump()}, upsert=True)

    def claim_digest_slot(self, slot: str) -> bool:
        """Atomically mark a schedule slot as sent; False if another run already claimed it."""
        r = self.db.preferences.update_one(
            {"_id": PREFS_ID, "last_digest_slot": {"$ne": slot}}, {"$set": {"last_digest_slot": slot}}, upsert=False
        )
        if r.matched_count:
            return True
        # no prefs doc yet
        if not self.db.preferences.find_one({"_id": PREFS_ID}):
            self.db.preferences.insert_one({"_id": PREFS_ID, "last_digest_slot": slot})
            return True
        return False

    def get_articles(self, ids: list[str]) -> list[Article]:
        return [Article.from_doc(d) for d in self.db.articles.find({"_id": {"$in": ids}})]

    def list_follows(self) -> list[FollowedStory]:
        return [FollowedStory.from_doc(d) for d in self.db.follows.find().sort("created_at", -1)]

    def get_follow(self, follow_id: str) -> FollowedStory | None:
        d = self.db.follows.find_one({"_id": follow_id})
        return FollowedStory.from_doc(d) if d else None

    def save_follow(self, f: FollowedStory) -> None:
        self.db.follows.replace_one({"_id": f.id}, f.to_doc(), upsert=True)

    def delete_follow(self, follow_id: str) -> bool:
        return self.db.follows.delete_one({"_id": follow_id}).deleted_count > 0

    def save_push(self, sub: PushSubscription) -> None:
        self.db.push_subscriptions.replace_one({"_id": sub.id}, {"_id": sub.id, **sub.model_dump()}, upsert=True)

    def list_push(self) -> list[PushSubscription]:
        return [PushSubscription.model_validate({k: v for k, v in d.items() if k != "_id"}) for d in self.db.push_subscriptions.find()]

    def delete_push(self, sub_id: str) -> bool:
        return self.db.push_subscriptions.delete_one({"_id": sub_id}).deleted_count > 0
