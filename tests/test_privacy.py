"""docs/TEST_PLAN.md section 1, privacy."""

from velink.privacy import TagStore, hash_tag


def test_hash_is_stable_salted_and_16_hex():
    h = hash_tag("E2000017221101441890ABCD", "salt-a")
    assert h == hash_tag("E2000017221101441890ABCD", "salt-a")
    assert h != hash_tag("E2000017221101441890ABCD", "salt-b")
    assert len(h) == 16
    int(h, 16)


def test_purge_deletes_old_keeps_new_and_flagged():
    store = TagStore(keep_s=600.0)
    store.seen("old", 0.0)
    store.seen("new", 500.0)
    store.seen("flagged", 0.0)
    store.flag("flagged")
    assert store.purge(700.0) == 1
    assert "old" not in store
    assert "new" in store
    assert "flagged" in store


def test_seen_again_refreshes_expiry():
    store = TagStore(keep_s=600.0)
    store.seen("a", 0.0)
    store.seen("a", 400.0)
    assert store.purge(700.0) == 0
    assert "a" in store


def test_flag_unknown_hash_keeps_it():
    store = TagStore(keep_s=1.0)
    store.flag("x")
    assert "x" in store
    assert store.purge(1e9) == 0
