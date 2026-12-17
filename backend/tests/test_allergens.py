from andaaz.allergens import of, summary


def test_allergens_of_ingredients():
    assert of("ghee") == ["milk"]
    assert of("cashew") == ["tree nuts"]
    assert of("asafoetida") == ["gluten"]
    assert of("rice") == [] and of(None) == []


def test_summary_groups_ingredient_ids():
    ings = [{"id": "g", "allergens": ["milk"]}, {"id": "c", "allergens": ["tree nuts"]},
            {"id": "m", "allergens": ["milk"]}, {"id": "r", "allergens": []}]
    assert summary(ings) == [{"allergen": "milk", "ingredient_ids": ["g", "m"]},
                             {"allergen": "tree nuts", "ingredient_ids": ["c"]}]
