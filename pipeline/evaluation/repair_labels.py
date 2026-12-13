"""Label matching for the repair sets: a need is a list of keyword groups (all groups must match, any keyword per group),
matched on normalized article text inside the item's laws. Independent of retrieval: it reads the database only."""
from __future__ import annotations
from functools import lru_cache
from pipeline.arabic import normalize

@lru_cache(maxsize=None)
def _n(s: str) -> str:
    return normalize(s)

def law_match(title: str, laws: list[str]) -> bool:
    t = _n(title)
    return any(_n(l) in t for l in laws)

def need_match(text: str, need: list[list[str]]) -> bool:
    t = _n(text)
    return all(any(_n(k) in t for k in group) for group in need)

def relevant(title: str, text: str, item: dict) -> bool:
    return law_match(title, item['laws']) and any(need_match(text, n) for n in item['needs'])
