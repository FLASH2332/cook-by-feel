from andaaz.grounding import finalise
from andaaz.roles import nutrition, tags
from andaaz.schema import validate
from handlers.bedrock import MERGE_PROMPT


def _sub(name, for_allergy=False, **kw):
    return {"name": name, "why": "why", "for_allergy": for_allergy, **kw}


def _recipe(ingredients, variants=()):
    return {"ingredients": ingredients, "variants": list(variants),
            "steps": [{"id": "s1", "text_en": "Cook", "start_s": 0, "end_s": 10, "ingredient_ids": []}],
            "duration_s": 10}


def test_validate_keeps_good_substitutes_and_variants_and_caps():
    raw = _recipe(
        [{"id": "j", "name": "jaggery", "category": "sweetener",
          "substitutes": [_sub("a"), {"name": "no why"}, "junk"] + [_sub(c) for c in "bcdefg"]}],
        [{"name": "with milk", "why": "richer", "changes": ["cook rice in milk", "", 3]},
         {"name": "empty", "why": "no changes", "changes": []}, {"why": "no name", "changes": ["x"]}]
        + [{"name": f"v{n}", "why": "w", "changes": list("abcdef")} for n in range(5)])
    recipe, problems = validate(raw)
    subs = recipe["ingredients"][0]["substitutes"]
    assert [s["name"] for s in subs] == list("abcdef")
    assert subs[0]["canonical"] is None and subs[0]["allergen_free_for"] == []
    assert any("substitutes" in p for p in problems)
    assert recipe["variants"][0] == {"name": "with milk", "why": "richer", "changes": ["cook rice in milk"]}
    assert len(recipe["variants"]) == 4 and len(recipe["variants"][1]["changes"]) == 4


def test_missing_fields_default_empty():
    recipe, _ = validate(_recipe([{"id": "r", "name": "rice", "category": "staple"}]))
    assert recipe["variants"] == [] and recipe["ingredients"][0]["substitutes"] == []


def test_substitutes_canonical_allergens_and_safe_swaps():
    ghee = {"id": "g", "name": "ghee", "category": "fat", "substitutes": [
        _sub("nallennai", for_allergy=True),        # sesame oil: free of milk, but brings sesame
        _sub("vennai", for_allergy=True),           # butter: still milk -> dropped
        _sub("vegan spread", for_allergy=True),     # unknown: can't vouch -> dropped
    ]}
    jaggery = {"id": "j", "name": "vellam", "category": "sweetener", "substitutes": [
        _sub("sugar"), _sub("gur"), _sub("Sugar"), _sub("palm sugar"), _sub("honey"), _sub("dates")]}
    # gur is jaggery itself; "Sugar" repeats; palm sugar stays unknown (no substring guess); capped at 3
    recipe = finalise(_recipe([ghee, jaggery]), [], {})
    g, j = recipe["ingredients"]
    assert [(s["canonical"], s["allergens"], s["allergen_free_for"]) for s in g["substitutes"]] == [
        ("sesame oil", ["sesame"], ["milk"])]
    assert [s["name"] for s in j["substitutes"]] == ["sugar", "palm sugar", "honey"]
    assert j["substitutes"][1]["canonical"] is None and j["substitutes"][1]["allergen_free_for"] == []


def test_non_allergy_swap_keeps_shared_allergen_but_claims_nothing():
    ghee = {"id": "g", "name": "ghee", "category": "fat", "substitutes": [_sub("butter"), _sub("coconut oil")]}
    g = finalise(_recipe([ghee]), [], {})["ingredients"][0]
    assert [(s["name"], s["allergen_free_for"]) for s in g["substitutes"]] == [("butter", []),
                                                                              ("coconut oil", ["milk"])]


def test_role_tags_from_text_and_ingredient():
    assert tags("creaminess and protein", "moong dal") == ["texture", "health"]
    assert tags("aroma and richness", "ghee") == ["flavour", "aroma"]
    assert tags("sweetness and a golden colour", "jaggery") == ["sweetness", "colour"]
    assert tags("a sour tang", None) == ["souring"]
    assert tags("balances the sweetness", "salt") == ["flavour"] and tags("cuts the heat", None) == ["flavour"]
    assert tags(None, "water") == [] and tags("crunch", None) == ["texture"]


def test_nutrition_hints_and_finalise_sets_them():
    assert nutrition("moong dal") == ["protein", "fibre"] and nutrition("water") == [] and nutrition(None) == []
    i = finalise(_recipe([{"id": "d", "name": "pasi paruppu", "category": "staple", "role": "body"}]), [], {})[
        "ingredients"][0]
    assert i["role_tags"] == ["texture", "health"] and i["nutrition"] == ["protein", "fibre"]


def test_merge_prompt_still_formats():
    text = MERGE_PROMPT.format(observations="[]", segments="[]", answers="[]", keys="", categories="", cue_kinds="")
    assert '"for_allergy": false' in text and 'variants (top level' in text
