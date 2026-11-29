# SPDX-License-Identifier: EUPL-1.2
"""Unit tests for elecciones29n_mcp.cache.TTLCache (time is simulated, no sleeping)."""

from elecciones29n_mcp.cache import TTLCache


class FakeClock:
    """Manually advanced clock."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_get_returns_none_for_missing_key():
    assert TTLCache(FakeClock()).get("x", ttl=10) is None


def test_value_is_returned_before_ttl_and_dropped_after():
    clock = FakeClock()
    cache = TTLCache(clock)
    cache.set("k", [1, 2])
    clock.now = 9
    assert cache.get("k", ttl=10) == [1, 2]
    clock.now = 10
    assert cache.get("k", ttl=10) is None
    assert cache.get("k", ttl=1000) is None  # the expired entry was removed


def test_same_entry_can_be_read_with_different_ttls():
    clock = FakeClock()
    cache = TTLCache(clock)
    cache.set("k", "v")
    clock.now = 20
    assert cache.get("k", ttl=10) is None
    cache.set("k", "v")
    clock.now = 25
    assert cache.get("k", ttl=3600) == "v"


def test_delete_removes_one_entry_and_ignores_missing_keys():
    cache = TTLCache(FakeClock())
    cache.set("a", 1)
    cache.set("b", 2)
    cache.delete("a")
    cache.delete("missing")
    assert cache.get("a", ttl=10) is None
    assert cache.get("b", ttl=10) == 2


def test_clear_removes_everything():
    cache = TTLCache(FakeClock())
    cache.set("k", 1)
    cache.clear()
    assert cache.get("k", ttl=10) is None
