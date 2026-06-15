"""Unit tests for core/metrics.py"""

from core.metrics import Metrics


class TestMetrics:
    def test_initial_state(self):
        m = Metrics()
        assert m.total_latency == 0.0
        assert m.total_accesses == 0
        assert m.level_accesses == {"registers": 0, "cache": 0, "ram": 0, "storage": 0}
        assert m.hits == {"registers": 0, "cache": 0, "ram": 0, "storage": 0}
        assert m.misses == {"registers": 0, "cache": 0, "ram": 0, "storage": 0}

    def test_record_hit(self):
        m = Metrics()
        m.record_access("cache", True, 8.0)
        assert m.total_accesses == 1
        assert m.total_latency == 8.0
        assert m.level_accesses["cache"] == 1
        assert m.hits["cache"] == 1
        assert m.misses["cache"] == 0

    def test_record_miss(self):
        m = Metrics()
        m.record_access("ram", False, 60.0)
        assert m.total_accesses == 1
        assert m.total_latency == 60.0
        assert m.level_accesses["ram"] == 1
        assert m.hits["ram"] == 0
        assert m.misses["ram"] == 1

    def test_multiple_accesses(self):
        m = Metrics()
        m.record_access("registers", True, 1.0)
        m.record_access("cache", False, 8.0)
        m.record_access("cache", True, 8.0)
        m.record_access("ram", False, 60.0)
        assert m.total_accesses == 4
        assert m.total_latency == 77.0
        assert m.hits["registers"] == 1
        assert m.misses["cache"] == 1
        assert m.hits["cache"] == 1

    def test_summary_no_accesses(self):
        m = Metrics()
        s = m.summary()
        assert s["total_accesses"] == 0.0
        assert s["total_latency"] == 0.0
        assert s["avg_latency"] == 0.0
        assert s["throughput"] == 0.0

    def test_summary_with_accesses(self):
        m = Metrics()
        m.record_access("cache", True, 8.0)
        m.record_access("ram", True, 60.0)
        s = m.summary()
        assert s["total_accesses"] == 2.0
        assert s["total_latency"] == 68.0
        assert s["avg_latency"] == 34.0
        assert s["throughput"] == 2.0 / 68.0

    def test_snapshot(self):
        m = Metrics()
        m.record_access("cache", True, 8.0)
        m.record_access("cache", False, 8.0)
        m.record_access("storage", True, 300.0)
        snap = m.snapshot()
        assert snap["level_accesses"]["cache"] == 2
        assert snap["hits"]["cache"] == 1
        assert snap["misses"]["cache"] == 1
        assert snap["level_accesses"]["storage"] == 1
        assert snap["hits"]["storage"] == 1
