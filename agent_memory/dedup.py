"""Near-duplicate check. Exact or near-exact text merges; related text is flagged."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

MERGE_AT = 0.92
FLAG_AT = 0.72
_NON_WORD = re.compile(r"[^a-z0-9\s]+")
_SPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    text = text.lower()
    text = _NON_WORD.sub(" ", text)
    return _SPACE.sub(" ", text).strip()


def similarity(a: str, b: str) -> float:
    left, right = normalize(a), normalize(b)
    if not left or not right:
        return 0.0
    if left == right:
        return 1.0
    left, right = left[:2000], right[:2000]
    tokens_a, tokens_b = set(left.split()), set(right.split())
    jaccard = len(tokens_a & tokens_b) / len(tokens_a | tokens_b) if tokens_a and tokens_b else 0.0
    sequence = SequenceMatcher(None, left, right).ratio()
    return max(jaccard, sequence)


def classify_duplicate(new: str, existing: str) -> str | None:
    """Return ``merge``, ``flag``, or ``None``.

    Merge only when the normalized text matches, or similarity is very high
    and the lengths are close. Extra detail is flagged instead of dropped.
    """
    left, right = normalize(new), normalize(existing)
    if left and left == right:
        return "merge"
    score = similarity(new, existing)
    if score >= MERGE_AT:
        shorter, longer = sorted((len(left), len(right)))
        if longer and shorter / longer >= 0.85:
            return "merge"
        return "flag"
    if score >= FLAG_AT:
        return "flag"
    return None


def merged_body(old: str, new: str) -> str:
    if normalize(old) == normalize(new):
        return old
    return new if len(new) > len(old) else old
