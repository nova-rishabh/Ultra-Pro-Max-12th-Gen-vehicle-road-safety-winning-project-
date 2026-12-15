"""Tag hashing and expiry. Design: docs/TRD.md section 4 (velink/privacy.py). Tests: docs/TEST_PLAN.md 1."""

from __future__ import annotations

import hashlib

HASH_HEX_CHARS = 16


def hash_tag(tag_epc: str, salt: str) -> str:
    """sha256(salt + epc), first 16 hex characters."""
    return hashlib.sha256((salt + tag_epc).encode("utf-8")).hexdigest()[:HASH_HEX_CHARS]


class TagStore:
    """Keeps tag hashes; unflagged ones are deleted keep_s seconds after last seen."""

    def __init__(self, keep_s: float) -> None:
        self._keep_s = keep_s
        self._last_seen: dict[str, float] = {}
        self._flagged: set[str] = set()

    def seen(self, tag_hash: str, t: float) -> None:
        self._last_seen.pop(tag_hash, None)  # re-insert, so the dict stays ordered by last seen
        self._last_seen[tag_hash] = t

    def flag(self, tag_hash: str) -> None:
        """Part of a violation: never purged."""
        self._flagged.add(tag_hash)

    def purge(self, t: float) -> int:
        """Delete unflagged hashes last seen more than keep_s ago. Return how many were deleted."""
        deleted = 0
        while self._last_seen:
            oldest = next(iter(self._last_seen))
            if t - self._last_seen[oldest] <= self._keep_s:
                break
            del self._last_seen[oldest]  # a flagged hash stays in _flagged
            deleted += oldest not in self._flagged
        return deleted

    def __contains__(self, tag_hash: str) -> bool:
        return tag_hash in self._last_seen or tag_hash in self._flagged

    def __len__(self) -> int:
        return len(set(self._last_seen) | self._flagged)
