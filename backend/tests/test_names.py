import pytest

from andaaz.names import canonical


@pytest.mark.parametrize("name,local,want", [
    ("vellam", [], "jaggery"), ("Gur", [], "jaggery"), ("गुड़", [], "jaggery"), ("வெல்லம்", [], "jaggery"),
    ("nei", [], "ghee"), ("pasi paruppu", [], "moong dal"), ("chawal", [], "rice"), ("Elaichi", [], "cardamom"),
    ("kaju", [], "cashew"), ("namak", [], "salt"), ("thanni", [], "water"), ("jeera", [], "cumin"),
    ("kali mirch", [], "black pepper"), ("உப்பு", [], "salt"), ("Jeerâ", [], "cumin"),
])
def test_synonyms(name, local, want):
    assert canonical(name, local) == want


def test_local_name_is_used_when_name_is_unknown():
    assert canonical("sweetener", ["vellam"]) == "jaggery"


def test_longest_alias_in_a_phrase_wins():
    assert canonical("roasted chana dal") == "chana dal"
    assert canonical("grated jaggery") == "jaggery"
    assert canonical("garlic cloves, crushed") == "garlic"


def test_plural_and_punctuation():
    assert canonical("Cashews.") == "cashew"
    assert canonical("curry-leaves") == "curry leaves"


def test_unknown_is_none():
    assert canonical("unobtainium") is None


def test_alias_must_be_a_whole_word():
    assert canonical("strain") is None  # contains "rai" (mustard) only inside a word
