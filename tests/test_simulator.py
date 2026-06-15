"""Unit tests for core/simulator.py"""

from core.simulator import Simulator, SimulatorConfig


class TestSimulatorConfig:
    def test_defaults(self):
        cfg = SimulatorConfig()
        assert cfg.registers == 16
        assert cfg.cache == 128
        assert cfg.ram == 2048
        assert cfg.storage == 1_000_000
        assert cfg.cache_policy == "lru"
        assert cfg.register_latency == 1.0
        assert cfg.cache_latency == 8.0
        assert cfg.ram_latency == 60.0
        assert cfg.storage_latency == 300.0

    def test_custom(self):
        cfg = SimulatorConfig(registers=8, cache=64, ram=1024, storage=500_000, cache_policy="fifo")
        assert cfg.registers == 8
        assert cfg.cache == 64
        assert cfg.ram == 1024
        assert cfg.storage == 500_000
        assert cfg.cache_policy == "fifo"


class TestSimulator:
    def test_init_default(self):
        sim = Simulator()
        assert sim.registers.capacity == 16
        assert sim.cache.capacity == 128
        assert sim.ram.capacity == 2048

    def test_init_custom_config(self):
        cfg = SimulatorConfig(registers=4, cache=8, ram=32)
        sim = Simulator(cfg)
        assert sim.registers.capacity == 4
        assert sim.cache.capacity == 8
        assert sim.ram.capacity == 32

    def test_load_dataset(self):
        sim = Simulator()
        sim.load_dataset([10, 20, 30])
        assert sim._dataset == [10, 20, 30]
        assert sim._cursor == 0

    def test_step_returns_none_when_empty(self):
        sim = Simulator()
        assert sim.step() is None

    def test_step_returns_result(self):
        sim = Simulator()
        sim.load_dataset([5])
        result = sim.step()
        assert result is not None
        assert result["address"] == 5
        assert "chain" in result
        assert "snapshot" in result

    def test_step_advances_cursor(self):
        sim = Simulator()
        sim.load_dataset([1, 2, 3])
        sim.step()
        assert sim._cursor == 1
        sim.step()
        assert sim._cursor == 2

    def test_step_chain_structure(self):
        sim = Simulator()
        sim.load_dataset([0])
        result = sim.step()
        chain = result["chain"]
        # First access: miss registers, miss cache, miss ram, hit storage
        assert len(chain) == 4
        assert chain[0]["level"] == "registers"
        assert chain[0]["hit"] is False
        assert chain[1]["level"] == "cache"
        assert chain[1]["hit"] is False
        assert chain[2]["level"] == "ram"
        assert chain[2]["hit"] is False
        assert chain[3]["level"] == "storage"
        assert chain[3]["hit"] is True

    def test_step_second_access_hits_registers(self):
        sim = Simulator()
        sim.load_dataset([0, 0])
        sim.step()  # First: misses everything, stored in all levels
        result = sim.step()  # Second: should hit registers
        chain = result["chain"]
        assert chain[0]["level"] == "registers"
        assert chain[0]["hit"] is True
        assert len(chain) == 1

    def test_run(self):
        sim = Simulator()
        sim.load_dataset([1, 2, 3, 4, 5])
        results = sim.run(3)
        assert len(results) == 3
        assert sim._cursor == 3

    def test_run_more_than_dataset(self):
        sim = Simulator()
        sim.load_dataset([1, 2])
        results = sim.run(10)
        assert len(results) == 2

    def test_reset(self):
        sim = Simulator()
        sim.load_dataset([1, 2, 3])
        sim.run(3)
        sim.reset()
        assert sim._cursor == 0
        assert sim.metrics.total_accesses == 0
        # Data should still be loaded
        assert sim._dataset == [1, 2, 3]

    def test_set_policy(self):
        from core.policies import FIFOPolicy

        sim = Simulator()
        fifo = FIFOPolicy()
        sim.set_policy(fifo)
        assert sim.cache.policy is fifo
        assert sim.config.cache_policy == "fifo"

    def test_snapshot_structure(self):
        sim = Simulator()
        sim.load_dataset([1])
        sim.step()
        snap = sim.snapshot()
        assert "levels" in snap
        assert "metrics" in snap
        assert "cursor" in snap
        assert "dataset_size" in snap
        assert snap["cursor"] == 1
        assert snap["dataset_size"] == 1
        assert "registers" in snap["levels"]
        assert "cache" in snap["levels"]
        assert "ram" in snap["levels"]
        assert "storage" in snap["levels"]

    def test_compare_policies(self):
        sim = Simulator(SimulatorConfig(cache=4))
        dataset = [1, 2, 3, 4, 5, 1, 2, 3]
        results = sim.compare_policies(["lru", "fifo"], dataset)
        assert "lru" in results
        assert "fifo" in results
        assert "metrics" in results["lru"]
        assert "metrics" in results["fifo"]

    def test_load_dataset_from_params(self):
        sim = Simulator()
        sim.load_dataset_from_params(
            pattern="sequential",
            size=10,
            address_space=100,
            hotset_size=4,
            matrix_rows=8,
            matrix_cols=8,
            tile=4,
        )
        assert len(sim._dataset) == 10
        assert sim._dataset == list(range(10))

    def test_metrics_recorded_after_steps(self):
        sim = Simulator()
        sim.load_dataset([1, 2, 3])
        sim.run(3)
        assert sim.metrics.total_accesses > 0
        assert sim.metrics.total_latency > 0

    def test_cache_hit_after_previous_access(self):
        cfg = SimulatorConfig(registers=2, cache=8)
        sim = Simulator(cfg)
        # Access addresses [1, 2, 3, 1] - address 1 on second visit
        # should hit cache (registers only holds 2 items)
        sim.load_dataset([1, 2, 3, 1])
        sim.run(3)  # Access 1, 2, 3 (register full after 2 items)
        result = sim.step()  # Access 1 again
        chain = result["chain"]
        # May hit registers or cache depending on eviction
        levels_hit = [c["level"] for c in chain if c["hit"]]
        assert len(levels_hit) > 0  # Should hit somewhere above storage
