from __future__ import annotations

from typing import Dict


class Metrics:
    def __init__(self) -> None:
        self.total_latency = 0.0
        self.total_accesses = 0
        self.level_accesses: Dict[str, int] = {
            "registers": 0,
            "cache": 0,
            "ram": 0,
            "storage": 0,
        }
        self.hits: Dict[str, int] = {
            "registers": 0,
            "cache": 0,
            "ram": 0,
            "storage": 0,
        }
        self.misses: Dict[str, int] = {
            "registers": 0,
            "cache": 0,
            "ram": 0,
            "storage": 0,
        }

    def record_access(self, level: str, hit: bool, latency: float) -> None:
        self.total_accesses += 1
        self.total_latency += latency
        self.level_accesses[level] += 1
        if hit:
            self.hits[level] += 1
        else:
            self.misses[level] += 1

    def summary(self) -> Dict[str, float]:
        avg_latency = 0.0
        if self.total_accesses > 0:
            avg_latency = self.total_latency / self.total_accesses
        throughput = 0.0
        if self.total_latency > 0:
            throughput = self.total_accesses / self.total_latency
        return {
            "total_accesses": float(self.total_accesses),
            "total_latency": self.total_latency,
            "avg_latency": avg_latency,
            "throughput": throughput,
        }

    def snapshot(self) -> Dict[str, Dict[str, int]]:
        return {
            "level_accesses": dict(self.level_accesses),
            "hits": dict(self.hits),
            "misses": dict(self.misses),
        }
