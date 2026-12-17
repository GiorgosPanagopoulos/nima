"""Article ids (a1, a2, ...) that the LLM writes into free text, mapped to the numbered sources shown."""

import re
from collections.abc import Callable, Iterable

_ID = re.compile(r"\[?\ba(\d{1,3})\b\]?")
_SENT = re.compile(r"(?<=[.;!?·])\s+")
_PAREN = re.compile(r"\(\s*((?:\[\d+\]\s*,?\s*)+)\)")


def ids_in(texts: Iterable[str]) -> list[int]:
    return list(dict.fromkeys(int(m) for t in texts for m in _ID.findall(t or "")))


def renumber(text: str, number: Callable[[int], int | None]) -> str:
    """Replace each aN with [n]. A sentence that cites an id with no number is dropped,
    so a raw id never reaches the reader and no claim keeps a citation it cannot show."""
    if not text or not _ID.search(text):
        return text
    out = []
    for sent in _SENT.split(text):
        nums = [number(int(k)) for k in _ID.findall(sent)]
        if any(n is None for n in nums):
            continue
        it = iter(nums)
        sent = _ID.sub(lambda _: f"[{next(it)}]", sent)
        sent = _PAREN.sub(lambda m: re.sub(r"[\s,]", "", m.group(1)), sent)
        out.append(sent)
    return " ".join(out).strip()
