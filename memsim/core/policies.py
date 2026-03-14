from __future__ import annotations

import random
from typing import Dict, List, Optional


class CachePolicy:
    name = "lru"

    def choose_victim(self, order: List[int], meta: Dict[int, int]) -> Optional[int]:
        if not order:
            return None
        return order[0]

    @staticmethod
    def default() -> "CachePolicy":
        return LRUPolicy()


class LRUPolicy(CachePolicy):
    name = "lru"

    def choose_victim(self, order: List[int], meta: Dict[int, int]) -> Optional[int]:
        if not order:
            return None
        return order[0]


class FIFOPolicy(CachePolicy):
    name = "fifo"

    def choose_victim(self, order: List[int], meta: Dict[int, int]) -> Optional[int]:
        if not order:
            return None
        return order[0]


class RandomPolicy(CachePolicy):
    name = "random"

    def choose_victim(self, order: List[int], meta: Dict[int, int]) -> Optional[int]:
        if not order:
            return None
        return random.choice(order)


def policy_from_name(name: str) -> CachePolicy:
    name = name.lower()
    if name == "lru":
        return LRUPolicy()
    if name == "fifo":
        return FIFOPolicy()
    if name == "random":
        return RandomPolicy()
    return LRUPolicy()
