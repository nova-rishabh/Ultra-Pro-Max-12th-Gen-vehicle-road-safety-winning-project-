"""Tag hashing and expiry. Design: docs/TRD.md section 4 (velink/privacy.py). Tests: docs/TEST_PLAN.md 1."""

from __future__ import annotations


def hash_tag(tag_epc: str, salt: str) -> str:
    """sha256(salt + epc), first 16 hex characters."""
    raise NotImplementedError("T04: Shaurya")


class TagStore:
    """Keeps tag hashes; unflagged ones are deleted keep_s seconds after last seen."""

    def __init__(self, keep_s: float) -> None:
        raise NotImplementedError("T04: Shaurya")

    def seen(self, tag_hash: str, t: float) -> None:
        raise NotImplementedError("T04: Shaurya")

    def flag(self, tag_hash: str) -> None:
        """Part of a violation: never purged."""
        raise NotImplementedError("T04: Shaurya")

    def purge(self, t: float) -> int:
        """Delete unflagged hashes last seen more than keep_s ago. Return how many were deleted."""
        raise NotImplementedError("T04: Shaurya")

    def __contains__(self, tag_hash: str) -> bool:
        raise NotImplementedError("T04: Shaurya")
