"""Fuzzy matching of names said in reports to records in the database."""
import difflib


def best_match(name, candidates, names_of, cutoff=0.75):
    """Return the candidate whose names best match `name`, or None.

    `names_of(candidate)` returns a list of lowercase names/aliases for it.
    Exact and containment matches win; otherwise a close spelling match is used.
    """
    if not name:
        return None
    needle = name.strip().lower()
    candidates = list(candidates)
    for cand in candidates:
        if needle in names_of(cand):
            return cand
    for cand in candidates:
        if any(n and (n in needle or needle in n) for n in names_of(cand)):
            return cand
    scored = []
    for cand in candidates:
        for n in names_of(cand):
            scored.append((difflib.SequenceMatcher(None, needle, n).ratio(), cand))
    scored.sort(key=lambda x: x[0], reverse=True)
    if scored and scored[0][0] >= cutoff:
        return scored[0][1]
    return None
