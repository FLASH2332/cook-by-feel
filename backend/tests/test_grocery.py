"""andaaz.grocery: the cart merge, what to buy, leave-out text, product matching and pack maths."""
import pytest

from andaaz import grocery as g


def cart(*items):
    return g.parse_cart({"items": [{"spinId": s, "skuId": "k" + s, "quantity": q, "itemName": n} for s, q, n in items]})


def test_merge_keeps_the_persons_own_items_and_adds_ours():
    mine = cart(("milk", 2, "Milk"))
    out = g.merge(mine, {}, {"rice": {"skuId": "krice", "quantity": 1}})
    assert out == [{"spinId": "milk", "skuId": "kmilk", "quantity": 2}, {"spinId": "rice", "skuId": "krice", "quantity": 1}]


def test_running_twice_does_not_double():
    want = {"rice": {"skuId": "krice", "quantity": 2, "name": "Rice"}}
    first = g.merge(cart(("milk", 1, "Milk")), {}, want)
    after = g.parse_cart({"items": [{"spinId": i["spinId"], "skuId": i["skuId"], "quantity": i["quantity"]} for i in first]})
    _, ledger = g.report(cart(("milk", 1, "Milk")), {}, after, want)
    assert ledger == {"rice": 2}
    assert g.merge(after, ledger, want) == first


def test_person_had_the_same_product_and_we_keep_their_part():
    want = {"rice": {"skuId": "krice", "quantity": 1}}
    assert g.merge(cart(("rice", 3, "Rice")), {}, want)[0]["quantity"] == 4
    assert g.merge(cart(("rice", 4, "Rice")), {"rice": 1}, want)[0]["quantity"] == 4   # second run


def test_undo_removes_only_ours():
    assert g.merge(cart(("milk", 1, "m"), ("rice", 4, "r")), {"rice": 1}, {}) == [
        {"spinId": "milk", "skuId": "kmilk", "quantity": 1}, {"spinId": "rice", "skuId": "krice", "quantity": 3}]
    assert g.merge(cart(("rice", 1, "r")), {"rice": 1}, {}) == []   # the person removed it themselves or it was only ours


def test_person_removed_our_item_in_swiggy():
    assert g.merge(cart(("milk", 1, "m")), {"rice": 2}, {}) == [{"spinId": "milk", "skuId": "kmilk", "quantity": 1}]


@pytest.mark.parametrize("bad", [None, [], {}, {"items": "x"}, {"items": [{"spinId": "a"}]},
                                 {"items": [{"spinId": "a", "skuId": "b", "quantity": "2"}]},
                                 {"items": [{"spinId": "a", "skuId": "b", "quantity": 1.5}]}, {"items": [None]}])
def test_unknown_cart_shapes_are_refused(bad):
    with pytest.raises(ValueError):
        g.parse_cart(bad)


def test_empty_cart_is_understood_only_when_stated():
    assert g.parse_cart({"items": []}) == {} and g.parse_cart({"cartAbsent": True}) == {}


def test_report_partial_capped_and_out_of_stock():
    want = {"a": {"skuId": "ka", "quantity": 3, "name": "A"}, "b": {"skuId": "kb", "quantity": 1, "name": "B"},
            "c": {"skuId": "kc", "quantity": 2, "name": "C"}}
    after = cart(("a", 2, "A"), ("c", 2, "C"))
    rows, ledger = g.report({}, {}, after, want)
    assert {r["spinId"]: (r["status"], r["got"]) for r in rows} == {"a": ("capped", 2), "b": ("out_of_stock", 0), "c": ("added", 2)}
    assert ledger == {"a": 2, "c": 2}
