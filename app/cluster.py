import re
from datetime import timedelta

import numpy as np

from .models import Article, Topic
from .text import fold, jaccard, shingles


def topic_text(t: Topic) -> str:
    return f"{t.name}. {t.description} {' '.join(t.keywords)}"


def _kw_pattern(kw: str) -> re.Pattern:
    k = re.escape(fold(kw))
    # short keywords (ΕΕ, AI) must match a whole word; longer ones act as stems (τουρκ -> τουρκια, τουρκικη)
    return re.compile(rf"\b{k}\b" if len(kw) <= 3 else rf"\b{k}")


def assign_topics(
    articles: list[Article], vecs: np.ndarray, topics: list[Topic], topic_vecs: np.ndarray, threshold: float
) -> list[list[str]]:
    sims = vecs @ topic_vecs.T
    pats = {t.id: [_kw_pattern(k) for k in t.keywords] for t in topics}
    out = []
    for i, a in enumerate(articles):
        text = fold(f"{a.title} {a.body[:1500]}")
        out.append(
            [
                t.id
                for j, t in enumerate(topics)
                if sims[i, j] >= threshold or any(p.search(text) for p in pats[t.id])
            ]
        )
    return out


def cluster_events(
    articles: list[Article], vecs: np.ndarray, threshold: float, window: timedelta = timedelta(hours=48)
) -> list[list[int]]:
    """Greedy centroid clustering in publication order. Returns lists of article indices."""
    order = sorted(range(len(articles)), key=lambda i: articles[i].published_at)
    clusters: list[list[int]] = []
    sums: list[np.ndarray] = []
    last = []
    for i in order:
        best, best_sim = -1, threshold
        for c, s in enumerate(sums):
            if articles[i].published_at - last[c] > window:
                continue
            sim = float(vecs[i] @ (s / np.linalg.norm(s)))
            if sim >= best_sim:
                best, best_sim = c, sim
        if best < 0:
            clusters.append([i])
            sums.append(vecs[i].astype(np.float32).copy())
            last.append(articles[i].published_at)
        else:
            clusters[best].append(i)
            sums[best] += vecs[i]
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
