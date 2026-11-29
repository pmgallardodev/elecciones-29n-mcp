# SPDX-License-Identifier: EUPL-1.2
"""Small bounded in-memory cache with time-to-live (TTL) expiry."""

import time
from collections import OrderedDict
from typing import Any, Callable, Hashable, Optional

# Default maximum number of entries kept by a cache.
DEFAULT_MAX_ENTRIES = 256


class TTLCache:
    """Bounded in-memory key/value cache whose entries expire after a given TTL.

    The TTL is supplied at read time (``get``), so the same cache can serve
    callers that need different lifetimes. Writers may also declare the TTL of
    an entry (``set(..., ttl=...)``) so expired entries can be evicted without
    being read again. When the cache is full, expired entries go first, then
    the least recently used ones. The clock is injectable so tests can simulate
    the passage of time without sleeping.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic, max_entries: int = DEFAULT_MAX_ENTRIES) -> None:
        """Creates an empty cache.

        Args:
            clock: Function returning the current time in seconds
                (monotonic by default).
            max_entries: Maximum number of entries kept (at least 1).
        """
        self._clock = clock
        self._max_entries = max(1, max_entries)
        # key -> (stamp, ttl declared by the writer or None, value); ordered from least to most recently used.
        self._store: "OrderedDict[Hashable, tuple[float, Optional[float], Any]]" = OrderedDict()

    def __len__(self) -> int:
        return len(self._store)

    def get(self, key: Hashable, ttl: float) -> Optional[Any]:
        """Returns the cached value for 'key', or None if missing or expired.

        Expired entries are removed when they are found; a hit marks the entry
        as the most recently used one.

        Args:
            key: Cache key.
            ttl: Maximum age (seconds) the entry may have to still be valid.
        """
        entry = self._store.get(key)
        if entry is None:
            return None
        stamp, _, value = entry
        if self._clock() - stamp >= ttl:
            del self._store[key]
            return None
        self._store.move_to_end(key)
        return value

    def set(self, key: Hashable, value: Any, ttl: Optional[float] = None) -> None:
        """Stores 'value' under 'key', stamping it with the current time.

        Args:
            key: Cache key.
            value: Value to store.
            ttl: Optional lifetime of the entry, used only to evict it once expired.
        """
        self._store[key] = (self._clock(), ttl, value)
        self._store.move_to_end(key)
        if len(self._store) > self._max_entries:
            self._evict()

    def _evict(self) -> None:
        """Drops expired entries, then the least recently used ones, until the cache fits."""
        now = self._clock()
        for key in [k for k, (stamp, ttl, _) in self._store.items() if ttl is not None and now - stamp >= ttl]:
            del self._store[key]
        while len(self._store) > self._max_entries:
            self._store.popitem(last=False)

    def delete(self, key: Hashable) -> None:
        """Removes the entry stored under 'key' (no error if it is missing)."""
        self._store.pop(key, None)

    def clear(self) -> None:
        """Removes every entry from the cache."""
        self._store.clear()
