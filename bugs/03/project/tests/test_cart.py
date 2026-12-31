from cart import Cart


def test_total():
    cart = Cart()
    cart.add("tea", 300)
    cart.add("milk", 120)
    assert cart.total() == 420


def test_new_cart_is_empty():
    first = Cart()
    first.add("tea", 300)
    assert Cart().total() == 0
