"""Unit tests for core/datasets.py"""

from core.datasets import (
    dataset_generator,
    large_matrix_access,
    random_access,
    repeated_access,
    sequential_access,
)


class TestSequentialAccess:
    def test_basic(self):
        addresses = list(sequential_access(5))
        assert addresses == [0, 1, 2, 3, 4]

    def test_with_start(self):
        addresses = list(sequential_access(3, start=10))
        assert addresses == [10, 11, 12]

    def test_zero_size(self):
        addresses = list(sequential_access(0))
        assert addresses == []

    def test_size_one(self):
        addresses = list(sequential_access(1, start=5))
        assert addresses == [5]


class TestRandomAccess:
    def test_correct_length(self):
        addresses = list(random_access(10, 100))
        assert len(addresses) == 10

    def test_within_address_space(self):
        addresses = list(random_access(50, 10))
        for addr in addresses:
            assert 0 <= addr < 10

    def test_zero_size(self):
        addresses = list(random_access(0, 100))
        assert addresses == []


class TestRepeatedAccess:
    def test_basic(self):
        hotset = [10, 20, 30]
        addresses = list(repeated_access(6, hotset))
        assert addresses == [10, 20, 30, 10, 20, 30]

    def test_single_hotset(self):
        hotset = [5]
        addresses = list(repeated_access(3, hotset))
        assert addresses == [5, 5, 5]

    def test_zero_size(self):
        hotset = [1, 2, 3]
        addresses = list(repeated_access(0, hotset))
        assert addresses == []


class TestLargeMatrixAccess:
    def test_basic_no_tiling(self):
        # 2x3 matrix, tile=2 (covers entire matrix)
        addresses = list(large_matrix_access(2, 3, 2))
        # row 0: 0*3+0=0, 0*3+1=1, row 1: 1*3+0=3, 1*3+1=4
        # then column tile 1: row 0: 0*3+2=2, row 1: 1*3+2=5
        expected = [0, 1, 3, 4, 2, 5]
        assert addresses == expected

    def test_tile_one(self):
        # 2x2 matrix, tile=1 -> processes each cell individually
        addresses = list(large_matrix_access(2, 2, 1))
        # tile=1: (0,0)=0, (0,1)=1, (1,0)=2, (1,1)=3
        expected = [0, 1, 2, 3]
        assert addresses == expected

    def test_length(self):
        # 4x4 matrix should produce exactly 16 addresses
        addresses = list(large_matrix_access(4, 4, 2))
        assert len(addresses) == 16

    def test_all_addresses_present(self):
        # All addresses 0..rows*cols-1 should appear
        rows, cols = 3, 3
        addresses = list(large_matrix_access(rows, cols, 2))
        assert sorted(addresses) == list(range(rows * cols))


class TestDatasetGenerator:
    def test_sequential(self):
        addresses = list(dataset_generator("sequential", 5, 100, 4, 8, 8, 2))
        assert addresses == [0, 1, 2, 3, 4]

    def test_random(self):
        addresses = list(dataset_generator("random", 10, 50, 4, 8, 8, 2))
        assert len(addresses) == 10
        for addr in addresses:
            assert 0 <= addr < 50

    def test_repeated(self):
        addresses = list(dataset_generator("repeated", 8, 100, 4, 8, 8, 2))
        assert len(addresses) == 8
        # hotset is [0, 1, 2, 3]
        expected = [0, 1, 2, 3, 0, 1, 2, 3]
        assert addresses == expected

    def test_matrix(self):
        addresses = list(dataset_generator("matrix", 100, 100, 4, 4, 4, 2))
        assert len(addresses) == 16  # 4x4 matrix
        assert sorted(addresses) == list(range(16))

    def test_unknown_pattern_defaults_to_sequential(self):
        addresses = list(dataset_generator("unknown", 3, 100, 4, 8, 8, 2))
        assert addresses == [0, 1, 2]

    def test_case_insensitive(self):
        addresses = list(dataset_generator("SEQUENTIAL", 3, 100, 4, 8, 8, 2))
        assert addresses == [0, 1, 2]
