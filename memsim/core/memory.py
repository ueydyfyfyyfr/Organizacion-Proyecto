from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .policies import CachePolicy


class MemoryAccessResult:
    def __init__(
        self,
        address: int,
        level: str,
        hit: bool,
        latency: float,
        value: Optional[int],
    ) -> None:
        self.address = address
        self.level = level
        self.hit = hit
        self.latency = latency
        self.value = value


class MemoryLevel:
    def __init__(self, name: str, capacity: int, latency: float) -> None:
        self.name = name
        self.capacity = capacity
        self.latency = latency
        self._store: Dict[int, int] = {}

    def has(self, address: int) -> bool:
        return address in self._store

    def get(self, address: int) -> Optional[int]:
        return self._store.get(address)

    def put(self, address: int, value: int) -> None:
        if len(self._store) >= self.capacity:
            self.evict_one()
        self._store[address] = value

    def evict_one(self) -> None:
        if self._store:
            address = next(iter(self._store))
            del self._store[address]

    def snapshot(self) -> Dict[str, int]:
        return {
            "capacity": self.capacity,
            "used": len(self._store),
        }

    def entries(self) -> Dict[int, int]:
        return dict(self._store)


class RegisterFile(MemoryLevel):
    def __init__(self, capacity: int = 16, latency: float = 1.0) -> None:
        super().__init__("registers", capacity, latency)


class RAM(MemoryLevel):
    def __init__(self, capacity: int = 2048, latency: float = 60.0) -> None:
        super().__init__("ram", capacity, latency)


class Storage(MemoryLevel):
    def __init__(self, capacity: int = 1_000_000, latency: float = 300.0) -> None:
        super().__init__("storage", capacity, latency)


class CacheLevel(MemoryLevel):
    def __init__(
        self,
        capacity: int = 128,
        latency: float = 8.0,
        policy: Optional[CachePolicy] = None,
    ) -> None:
        super().__init__("cache", capacity, latency)
        self.policy = policy or CachePolicy.default()
        self._order: List[int] = []
        self._meta: Dict[int, int] = {}
        self._tick = 0

    def set_policy(self, policy: CachePolicy) -> None:
        self.policy = policy
        self._order = []
        self._meta = {}
        self._tick = 0

    def get(self, address: int) -> Optional[int]:
        value = super().get(address)
        if value is not None:
            self._touch(address)
        return value

    def put(self, address: int, value: int) -> None:
        if address in self._store:
            self._store[address] = value
            self._touch(address)
            return
        if len(self._store) >= self.capacity:
            self.evict_one()
        self._store[address] = value
        self._touch(address)

    def evict_one(self) -> None:
        victim = self.policy.choose_victim(self._order, self._meta)
        if victim is None:
            return
        if victim in self._store:
            del self._store[victim]
        if victim in self._meta:
            del self._meta[victim]
        if victim in self._order:
            self._order.remove(victim)

    def _touch(self, address: int) -> None:
        self._tick += 1
        self._meta[address] = self._tick
        if address in self._order:
            self._order.remove(address)
        self._order.append(address)

    def snapshot(self) -> Dict[str, int]:
        base = super().snapshot()
        base.update({"policy": self.policy.name})
        return base
