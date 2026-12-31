from cart import Cart


def test_carts_do_not_share_items():
    first, second = Cart(), Cart()
    first.add("tea", 300)
    second.add("milk", 120)
    assert (first.total(), second.total()) == (300, 120)


def test_the_starting_list_is_copied():
    start = [("tea", 300)]
    first, second = Cart(start), Cart(start)
    first.add("milk", 120)
    assert start == [("tea", 300)]
    assert second.total() == 300


def test_an_empty_starting_list_is_copied_too():
    start = []
    Cart(start).add("tea", 300)
    assert start == []
