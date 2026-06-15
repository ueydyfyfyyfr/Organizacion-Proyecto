from __future__ import annotations

from typing import Dict, Iterable, List, Optional

from .datasets import dataset_generator
from .memory import CacheLevel, MemoryAccessResult, RAM, RegisterFile, Storage
from .metrics import Metrics
from .policies import CachePolicy, policy_from_name


class SimulatorConfig:
    def __init__(
        self,
        registers: int = 16,
        cache: int = 128,
        ram: int = 2048,
        storage: int = 1_000_000,
        cache_policy: str = "lru",
        register_latency: float = 1.0,
        cache_latency: float = 8.0,
        ram_latency: float = 60.0,
        storage_latency: float = 300.0,
    ) -> None:
        self.registers = registers
        self.cache = cache
        self.ram = ram
        self.storage = storage
        self.cache_policy = cache_policy
        self.register_latency = register_latency
        self.cache_latency = cache_latency
        self.ram_latency = ram_latency
        self.storage_latency = storage_latency


class Simulator:
    def __init__(self, config: Optional[SimulatorConfig] = None) -> None:
        self.config = config or SimulatorConfig()
        self._dataset: List[int] = []
        self._cursor = 0
        self._build_levels()

    def reset(self) -> None:
        self._build_levels()
        self._cursor = 0

    def _build_levels(self) -> None:
        self.registers = RegisterFile(self.config.registers, self.config.register_latency)
        self.cache = CacheLevel(
            self.config.cache,
            self.config.cache_latency,
            policy_from_name(self.config.cache_policy),
        )
        self.ram = RAM(self.config.ram, self.config.ram_latency)
        self.storage = Storage(self.config.storage, self.config.storage_latency)
        self.metrics = Metrics()
        self._hierarchy = [self.registers, self.cache, self.ram, self.storage]

    def set_policy(self, policy: CachePolicy) -> None:
        self.cache.set_policy(policy)
        self.config.cache_policy = policy.name

    def load_dataset(self, dataset: Iterable[int]) -> None:
        self._dataset = list(dataset)
        self._cursor = 0

    def step(self) -> Optional[Dict[str, object]]:
        if self._cursor >= len(self._dataset):
            return None
        address = self._dataset[self._cursor]
        self._cursor += 1
        result_chain = self._access(address)
        snapshot = self.snapshot()
        return {
            "address": address,
            "chain": [self._result_to_dict(r) for r in result_chain],
            "snapshot": snapshot,
        }

    def run(self, steps: int) -> List[Dict[str, object]]:
        results = []
        for _ in range(steps):
            result = self.step()
            if result is None:
                break
            results.append(result)
        return results

    def _access(self, address: int) -> List[MemoryAccessResult]:
        chain: List[MemoryAccessResult] = []
        for i, level in enumerate(self._hierarchy):
            value = level.get(address)
            if value is None and level is self.storage:
                value = address
                self.storage.put(address, value)
            if value is not None:
                chain.append(MemoryAccessResult(address, level.name, True, level.latency, value))
                self.metrics.record_access(level.name, True, level.latency)
                for upper in self._hierarchy[:i]:
                    upper.put(address, value)
                return chain
            chain.append(MemoryAccessResult(address, level.name, False, level.latency, None))
            self.metrics.record_access(level.name, False, level.latency)
        return chain

    def snapshot(self) -> Dict[str, object]:
        return {
            "levels": {
                "registers": self.registers.snapshot(),
                "cache": self.cache.snapshot(),
                "ram": self.ram.snapshot(),
                "storage": self.storage.snapshot(),
            },
            "metrics": {
                **self.metrics.summary(),
                **self.metrics.snapshot(),
            },
            "cursor": self._cursor,
            "dataset_size": len(self._dataset),
        }

    def compare_policies(
        self, policy_names: List[str], dataset: Iterable[int]
    ) -> Dict[str, Dict[str, object]]:
        results: Dict[str, Dict[str, object]] = {}
        for name in policy_names:
            self.reset()
            self.set_policy(policy_from_name(name))
            self.load_dataset(dataset)
            self.run(len(self._dataset))
            results[name] = self.snapshot()
        return results

    def load_dataset_from_params(
        self,
        pattern: str,
        size: int,
        address_space: int,
        hotset_size: int,
        matrix_rows: int,
        matrix_cols: int,
        tile: int,
    ) -> None:
        dataset = dataset_generator(
            pattern,
            size,
            address_space,
            hotset_size,
            matrix_rows,
            matrix_cols,
            tile,
        )
        self.load_dataset(dataset)

    def _result_to_dict(self, result: MemoryAccessResult) -> Dict[str, object]:
        return {
            "address": result.address,
            "level": result.level,
            "hit": result.hit,
            "latency": result.latency,
            "value": result.value,
        }
