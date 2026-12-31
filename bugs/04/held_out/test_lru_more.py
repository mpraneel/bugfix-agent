from lru import LRUCache


def test_writing_an_existing_key_keeps_it():
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("a", 10)
    cache.put("c", 3)
    assert cache.get("a") == 10
    assert cache.get("b") is None
    assert len(cache) == 2


def test_missing_keys_give_the_default_and_change_nothing():
    cache = LRUCache(2)
    cache.put("a", None)
    assert cache.get("x", "default") == "default"
    assert cache.get("a", "default") is None
    assert len(cache) == 1


def test_order_after_mixed_use():
    cache = LRUCache(3)
    for key in "abc":
        cache.put(key, key)
    cache.get("a")
    cache.get("b")
    cache.put("d", "d")
    cache.put("e", "e")
    assert [key for key in "abcde" if cache.get(key)] == ["b", "d", "e"]
