"""Unit tests for core/memory.py"""

from core.memory import (
    CacheLevel,
    MemoryAccessResult,
    MemoryLevel,
    RAM,
    RegisterFile,
    Storage,
)
from core.policies import FIFOPolicy, LRUPolicy, RandomPolicy


class TestMemoryAccessResult:
    def test_attributes(self):
        r = MemoryAccessResult(address=10, level="cache", hit=True, latency=8.0, value=42)
        assert r.address == 10
        assert r.level == "cache"
        assert r.hit is True
        assert r.latency == 8.0
        assert r.value == 42

    def test_miss_result(self):
        r = MemoryAccessResult(address=5, level="ram", hit=False, latency=60.0, value=None)
        assert r.hit is False
        assert r.value is None


class TestMemoryLevel:
    def test_init(self):
        level = MemoryLevel("test", capacity=4, latency=10.0)
        assert level.name == "test"
        assert level.capacity == 4
        assert level.latency == 10.0

    def test_has_empty(self):
        level = MemoryLevel("test", 4, 10.0)
        assert level.has(0) is False

    def test_put_and_has(self):
        level = MemoryLevel("test", 4, 10.0)
        level.put(10, 100)
        assert level.has(10) is True

    def test_get_existing(self):
        level = MemoryLevel("test", 4, 10.0)
        level.put(10, 100)
        assert level.get(10) == 100

    def test_get_nonexistent(self):
        level = MemoryLevel("test", 4, 10.0)
        assert level.get(99) is None

    def test_evict_on_capacity(self):
        level = MemoryLevel("test", 2, 10.0)
        level.put(1, 10)
        level.put(2, 20)
        level.put(3, 30)
        # First inserted should be evicted
        assert level.has(1) is False
        assert level.has(2) is True
        assert level.has(3) is True

    def test_evict_one_empty(self):
        level = MemoryLevel("test", 4, 10.0)
        # Should not raise
        level.evict_one()

    def test_snapshot(self):
        level = MemoryLevel("test", 4, 10.0)
        level.put(1, 10)
        level.put(2, 20)
        snap = level.snapshot()
        assert snap == {"capacity": 4, "used": 2}

    def test_entries(self):
        level = MemoryLevel("test", 4, 10.0)
        level.put(1, 10)
        level.put(2, 20)
        entries = level.entries()
        assert entries == {1: 10, 2: 20}


class TestRegisterFile:
    def test_defaults(self):
        rf = RegisterFile()
        assert rf.name == "registers"
        assert rf.capacity == 16
        assert rf.latency == 1.0

    def test_custom(self):
        rf = RegisterFile(capacity=8, latency=0.5)
        assert rf.capacity == 8
        assert rf.latency == 0.5

    def test_put_and_get(self):
        rf = RegisterFile(capacity=4)
        rf.put(0, 100)
        assert rf.get(0) == 100


class TestRAM:
    def test_defaults(self):
        ram = RAM()
        assert ram.name == "ram"
        assert ram.capacity == 2048
        assert ram.latency == 60.0

    def test_custom(self):
        ram = RAM(capacity=512, latency=50.0)
        assert ram.capacity == 512
        assert ram.latency == 50.0


class TestStorage:
    def test_defaults(self):
        storage = Storage()
        assert storage.name == "storage"
        assert storage.capacity == 1_000_000
        assert storage.latency == 300.0

    def test_custom(self):
        storage = Storage(capacity=500_000, latency=200.0)
        assert storage.capacity == 500_000
        assert storage.latency == 200.0


class TestCacheLevel:
    def test_defaults(self):
        cache = CacheLevel()
        assert cache.name == "cache"
        assert cache.capacity == 128
        assert cache.latency == 8.0
        assert isinstance(cache.policy, LRUPolicy)

    def test_custom_policy(self):
        cache = CacheLevel(policy=FIFOPolicy())
        assert isinstance(cache.policy, FIFOPolicy)

    def test_put_and_get(self):
        cache = CacheLevel(capacity=4)
        cache.put(1, 100)
        assert cache.get(1) == 100

    def test_get_nonexistent(self):
        cache = CacheLevel(capacity=4)
        assert cache.get(99) is None

    def test_put_updates_existing(self):
        cache = CacheLevel(capacity=4)
        cache.put(1, 100)
        cache.put(1, 200)
        assert cache.get(1) == 200

    def test_eviction_lru(self):
        cache = CacheLevel(capacity=3, policy=LRUPolicy())
        cache.put(1, 10)
        cache.put(2, 20)
        cache.put(3, 30)
        # Access 1 so it becomes most recently used
        cache.get(1)
        # Insert 4 -> should evict 2 (least recently used)
        cache.put(4, 40)
        assert cache.get(2) is None
        assert cache.get(1) == 10
        assert cache.get(3) == 30
        assert cache.get(4) == 40

    def test_eviction_fifo(self):
        cache = CacheLevel(capacity=3, policy=FIFOPolicy())
        cache.put(1, 10)
        cache.put(2, 20)
        cache.put(3, 30)
        # Insert 4 -> FIFO evicts the first in order (1)
        cache.put(4, 40)
        assert cache.get(1) is None
        assert cache.get(4) == 40

    def test_set_policy(self):
        cache = CacheLevel(capacity=4)
        cache.put(1, 10)
        random_policy = RandomPolicy()
        cache.set_policy(random_policy)
        assert cache.policy is random_policy
        # Internal state reset
        assert cache._order == []
        assert cache._meta == {}

    def test_snapshot_includes_policy(self):
        cache = CacheLevel(capacity=4, policy=FIFOPolicy())
        cache.put(1, 10)
        snap = cache.snapshot()
        assert snap["policy"] == "fifo"
        assert snap["capacity"] == 4
        assert snap["used"] == 1

    def test_evict_one_with_no_victim(self):
        cache = CacheLevel(capacity=4)
        # Empty cache, evict_one should not crash
        cache.evict_one()
