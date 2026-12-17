from andaaz.measures import resolve


def ing(category, phrase_key, **amount):
    base = dict(phrase=None, phrase_key=phrase_key, count=None, min=None, max=None,
                unit=None, frame_s=None, source="speech", confirmed=False)
    return {"id": "x", "name": "x", "category": category, "amount": {**base, **amount}}


def got(i, family=None):
    a = resolve(i, family or {})["amount"]
    return a["min"], a["max"], a["unit"]


def test_konjam_ghee():
    a = resolve(ing("fat", "a_little"), {})["amount"]
    assert (a["min"], a["max"], a["unit"], a["source"], a["confirmed"]) == (1, 2, "tbsp", "code", False)


def test_ek_mutthi_rice():
    assert got(ing("staple", "handful")) == (30, 50, "g")


def test_family_katori():
    a = resolve(ing("staple", "katori", count=2), {"katori": 150})["amount"]
    assert (a["min"], a["max"], a["unit"], a["source"], a["count"]) == (300, 300, "ml", "family", 2)


def test_katori_without_family_measure_is_unresolved():
    assert got(ing("staple", "katori", count=2)) == (None, None, None)


def test_katori_without_count_is_unresolved():
    assert got(ing("staple", "katori"), {"katori": 150}) == (None, None, None)


def test_unknown_combination_is_unresolved():
    assert got(ing("liquid", "handful")) == (None, None, None)


def test_paati_confirmed_amount_is_untouched():
    i = ing("fat", "a_little", min=3, max=3, unit="tbsp", source="paati", confirmed=True)
    assert resolve(i, {}) == i


def test_resolving_again_after_measure_is_removed_clears_the_range():
    once = resolve(ing("staple", "katori", count=2), {"katori": 150})
    assert got(once) == (None, None, None)


def test_one_spoon_by_default():
    assert got(ing("sweetener", "spoon")) == (2, 3, "tsp")


def test_two_ladles():
    a = resolve(ing("liquid", "ladle", count=2), {})["amount"]
    assert (a["min"], a["max"], a["unit"], a["source"]) == (100, 160, "ml", "code")


def test_family_glass_beats_household_glass():
    a = resolve(ing("liquid", "glass"), {"glass": 300})["amount"]
    assert (a["min"], a["max"], a["unit"], a["source"]) == (300, 300, "ml", "family")


def test_household_cup_is_a_tea_cup():
    assert got(ing("staple", "cup")) == (150, 200, "ml")


def test_to_taste_keeps_a_fallback_range():
    assert got(ing("salt", "to_taste")) == (0.5, 1, "tsp")


def test_exact_is_untouched():
    i = ing("staple", "exact", min=2, max=2, unit="cup")
    assert resolve(i, {}) == i
