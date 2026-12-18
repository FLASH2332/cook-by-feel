"""Why each ingredient is there, as tags from a fixed set, plus general nutrition hints.

The model writes `role` in free words ("creaminess and protein"). Code turns that into tags with a keyword
table, and adds tags every cook would agree on from the canonical ingredient (jaggery always sweetens and
colours). Nutrition hints are general information about the ingredient, not about this recipe's amounts,
and not medical advice.
"""
import re
from typing import Optional

TAGS = ("flavour", "sweetness", "texture", "aroma", "colour", "health", "binding", "souring", "heat")

# Word stems matched at the start of a word in the role text.
KEYWORDS = {
    "flavour": "flavo|taste|savour|savor|umami|salt|balanc|season|temper|tadka|depth|rich",
    "sweetness": "sweet|sugar",
    "texture": "textur|crunch|crisp|cream|body|thick|soft|mouthfeel|bite|smooth|mush|fluff",
    "aroma": "aroma|fragran|smell|scent|perfum",
    "colour": "colou|color|golden|brown|hue",
    "health": "health|protein|digest|nutri|fibre|fiber|iron|vitamin|energy|medicin",
    "binding": "bind|hold|glue|set",
    "souring": "sour|tang|acid",
    "heat": "heat|spicy|hot|pungen|chill|kick|fiery",
}
_PATTERNS = {tag: re.compile(rf"\b(?:{words})") for tag, words in KEYWORDS.items()}
# "balances the sweetness" is about flavour, not sweetness: drop the object of these verbs before matching.
_AGAINST = re.compile(r"\b(?:balanc|cut|offset|tame|reduc|counter)\w*\s+(?:the\s+|a\s+|its\s+)?\w+")

# canonical -> tags that hold whatever the role text says.
BY_INGREDIENT = {
    "rice": "texture", "moong dal": "texture health", "toor dal": "texture health", "urad dal": "texture binding",
    "chana dal": "texture health", "masoor dal": "texture health", "chickpeas": "texture health",
    "kidney beans": "texture health", "jaggery": "sweetness colour", "sugar": "sweetness", "honey": "sweetness",
    "raisins": "sweetness", "ghee": "flavour aroma", "butter": "flavour", "cardamom": "aroma",
    "cashew": "texture", "almond": "texture", "pistachio": "texture colour", "peanut": "texture",
    "salt": "flavour", "turmeric": "colour", "red chilli powder": "heat colour", "dried red chilli": "heat",
    "green chilli": "heat", "black pepper": "heat", "ginger": "heat", "dry ginger": "heat",
    "tamarind": "souring", "lemon": "souring", "curd": "souring", "tomato": "souring", "asafoetida": "aroma",
    "curry leaves": "aroma", "cumin": "aroma", "coriander leaves": "aroma", "saffron": "colour aroma",
    "edible camphor": "aroma", "nutmeg": "aroma", "clove": "aroma", "cinnamon": "aroma", "fennel": "aroma",
    "gram flour": "binding", "rice flour": "binding", "coconut": "texture", "coconut milk": "texture",
    "milk": "texture", "mustard seeds": "flavour", "fenugreek": "flavour",
}

# canonical -> general nutrition hints (what the ingredient mainly brings). Not medical advice.
_PULSE = ["protein", "fibre"]
_NUT = ["fat", "protein"]
NUTRITION: dict[str, list[str]] = {
    "rice": ["carbohydrate (energy)"], "semolina": ["carbohydrate (energy)"], "wheat flour": ["carbohydrate", "fibre"],
    "moong dal": _PULSE, "toor dal": _PULSE, "urad dal": _PULSE, "chana dal": _PULSE, "masoor dal": _PULSE,
    "chickpeas": _PULSE, "kidney beans": _PULSE, "gram flour": _PULSE,
    "peanut": _NUT, "cashew": _NUT, "almond": _NUT, "pistachio": _NUT,
    "jaggery": ["sugar", "small amounts of iron and minerals"], "sugar": ["sugar"], "honey": ["sugar"],
    "raisins": ["sugar", "some fibre"],
    "ghee": ["fat (mostly saturated)"], "butter": ["fat (mostly saturated)"], "coconut oil": ["fat (mostly saturated)"],
    "oil": ["fat"], "sesame oil": ["fat"], "mustard oil": ["fat"],
    "coconut": ["fat (mostly saturated)", "fibre"], "coconut milk": ["fat (mostly saturated)"],
    "milk": ["protein", "calcium"], "curd": ["protein", "calcium"], "paneer": ["protein", "fat", "calcium"],
    "egg": ["protein"], "salt": ["sodium"],
    "spinach": ["fibre", "iron"], "lemon": ["vitamin C"], "tomato": ["vitamin C"],
}


def tags(role: Optional[str], canonical: Optional[str]) -> list[str]:
    text = _AGAINST.sub("balance", (role or "").casefold())
    found = set(BY_INGREDIENT.get(canonical, "").split())
    found |= {tag for tag, pattern in _PATTERNS.items() if pattern.search(text)}
    return [t for t in TAGS if t in found]


def nutrition(canonical: Optional[str]) -> list[str]:
    return list(NUTRITION.get(canonical, []))
