"""Calendar-title rules and dish matching (pure)."""
import pytest

from andaaz import suggest


@pytest.mark.parametrize("title,kind", [
    ("Asha's birthday", "birthday"), ("Diwali at Amma's", "festival"), ("Puja at home", "puja"), ("Dinner with the Rao family", "dinner"),
    ("Sunday lunch", "lunch"), ("Housewarming party", "party"), ("Guests coming", "guests"), ("Onam sadya", "festival"),
    ("Team meeting", None), ("Dentist 4pm", None), ("Lunch meeting with Raj", None), ("Flight to Delhi", None), ("", None)])
def test_titles(title, kind):
    got = suggest.classify(title)
    assert (got["kind"] if got else None) == kind


def test_title_is_cleaned_and_capped():
    got = suggest.classify("<script>alert(1)</script> birthday " + "x" * 300)
    assert "<" not in got["name"] and len(got["name"]) <= 80


LIB = [{"id": "s1", "title": "Plum Cake", "status": "READY", "demo": True, "ingredients": []},
       {"id": "m1", "title": "Mum's plum cake", "status": "READY", "demo": False, "ingredients": []},
       {"id": "m2", "title": "Biryani", "status": "UPLOADING", "demo": False, "ingredients": []},
       {"id": "m3", "title": "Soup", "status": "READY", "demo": False, "ingredients": ["rice"]}]


def test_own_recipes_first_then_samples_then_the_name_and_three_at_most():
    got = suggest.suggestions(["plum cake", "biryani", "rice", "kulkuls", "extra"], LIB)
    assert [(g["dish"], g["recipeId"]) for g in got] == [("plum cake", "m1"), ("biryani", None), ("rice", "m3")]
    assert suggest.suggestions(["plum cake"], LIB[:1])[0]["sample"] is True


def test_long_prep_is_mentioned_and_short_prep_is_not():
    prep = lambda rid: [{"text_en": "Soak dal", "lead_min": 600}, {"text_en": "Chop", "lead_min": 30}]
    assert "Soak dal" in suggest.suggestions(["plum cake"], LIB, prep)[0]["prep"]
    assert suggest.suggestions(["plum cake"], LIB, lambda r: [{"text_en": "Chop", "lead_min": 30}])[0]["prep"] is None
