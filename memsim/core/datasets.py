from __future__ import annotations

import random
from typing import Iterable, Iterator, List


def sequential_access(size: int, start: int = 0) -> Iterator[int]:
    for i in range(size):
        yield start + i


def random_access(size: int, address_space: int) -> Iterator[int]:
    for _ in range(size):
        yield random.randint(0, address_space - 1)


def repeated_access(size: int, hotset: List[int]) -> Iterator[int]:
    for i in range(size):
        yield hotset[i % len(hotset)]


def large_matrix_access(rows: int, cols: int, tile: int) -> Iterable[int]:
    for r in range(0, rows, tile):
        for c in range(0, cols, tile):
            for i in range(r, min(r + tile, rows)):
                for j in range(c, min(c + tile, cols)):
                    yield i * cols + j


_PATTERNS = {"sequential", "random", "repeated", "matrix"}


def dataset_generator(
    pattern: str,
    size: int,
    address_space: int,
    hotset_size: int,
    matrix_rows: int,
    matrix_cols: int,
    tile: int,
) -> Iterable[int]:
    pattern = pattern.lower()
    if pattern == "sequential":
        return sequential_access(size, start=0)
    if pattern == "random":
        return random_access(size, address_space)
    if pattern == "repeated":
        hotset = list(range(hotset_size))
        return repeated_access(size, hotset)
    if pattern == "matrix":
        return large_matrix_access(matrix_rows, matrix_cols, tile)
    raise ValueError(
        f"unknown dataset pattern {pattern!r}, expected one of {sorted(_PATTERNS)}"
    )
