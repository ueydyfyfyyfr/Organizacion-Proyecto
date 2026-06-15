"""Unit tests for core/policies.py"""

from core.policies import (
    CachePolicy,
    FIFOPolicy,
    LRUPolicy,
    RandomPolicy,
    policy_from_name,
)


class TestLRUPolicy:
    def test_name(self):
        policy = LRUPolicy()
        assert policy.name == "lru"

    def test_choose_victim_empty(self):
        policy = LRUPolicy()
        assert policy.choose_victim([], {}) is None

    def test_choose_victim_returns_first(self):
        policy = LRUPolicy()
        order = [10, 20, 30]
        meta = {10: 1, 20: 2, 30: 3}
        assert policy.choose_victim(order, meta) == 10

    def test_choose_victim_single_element(self):
        policy = LRUPolicy()
        order = [42]
        meta = {42: 1}
        assert policy.choose_victim(order, meta) == 42


class TestFIFOPolicy:
    def test_name(self):
        policy = FIFOPolicy()
        assert policy.name == "fifo"

    def test_choose_victim_empty(self):
        policy = FIFOPolicy()
        assert policy.choose_victim([], {}) is None

    def test_choose_victim_returns_first(self):
        policy = FIFOPolicy()
        order = [5, 10, 15]
        meta = {5: 1, 10: 2, 15: 3}
        assert policy.choose_victim(order, meta) == 5

    def test_choose_victim_single_element(self):
        policy = FIFOPolicy()
        order = [99]
        meta = {99: 1}
        assert policy.choose_victim(order, meta) == 99


class TestRandomPolicy:
    def test_name(self):
        policy = RandomPolicy()
        assert policy.name == "random"

    def test_choose_victim_empty(self):
        policy = RandomPolicy()
        assert policy.choose_victim([], {}) is None

    def test_choose_victim_returns_element_from_order(self):
        policy = RandomPolicy()
        order = [1, 2, 3, 4, 5]
        meta = {1: 1, 2: 2, 3: 3, 4: 4, 5: 5}
        victim = policy.choose_victim(order, meta)
        assert victim in order

    def test_choose_victim_single_element(self):
        policy = RandomPolicy()
        order = [7]
        meta = {7: 1}
        assert policy.choose_victim(order, meta) == 7


class TestCachePolicyBase:
    def test_default_returns_lru(self):
        policy = CachePolicy.default()
        assert isinstance(policy, LRUPolicy)

    def test_base_class_name(self):
        policy = CachePolicy()
        assert policy.name == "lru"

    def test_base_choose_victim_empty(self):
        policy = CachePolicy()
        assert policy.choose_victim([], {}) is None

    def test_base_choose_victim(self):
        policy = CachePolicy()
        order = [100, 200]
        meta = {100: 1, 200: 2}
        assert policy.choose_victim(order, meta) == 100


class TestPolicyFromName:
    def test_lru(self):
        policy = policy_from_name("lru")
        assert isinstance(policy, LRUPolicy)

    def test_fifo(self):
        policy = policy_from_name("fifo")
        assert isinstance(policy, FIFOPolicy)

    def test_random(self):
        policy = policy_from_name("random")
        assert isinstance(policy, RandomPolicy)

    def test_uppercase(self):
        policy = policy_from_name("LRU")
        assert isinstance(policy, LRUPolicy)

    def test_mixed_case(self):
        policy = policy_from_name("Fifo")
        assert isinstance(policy, FIFOPolicy)

    def test_unknown_returns_lru(self):
        policy = policy_from_name("unknown")
        assert isinstance(policy, LRUPolicy)

    def test_empty_string_returns_lru(self):
        policy = policy_from_name("")
        assert isinstance(policy, LRUPolicy)
