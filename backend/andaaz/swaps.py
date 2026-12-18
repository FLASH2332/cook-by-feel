"""Substitutes the model suggested, checked by code: names, allergens, and which allergies a swap avoids."""
from typing import Optional

from andaaz import allergens
from andaaz.names import INDEX, key
from andaaz.schema import MAX_SUBSTITUTES, Ingredient, Substitute


def exact_canonical(name: str) -> Optional[str]:
    """Whole-name alias match only. names.canonical's substring fallback would read "palm sugar" as sugar
    or "vegan butter" as butter, and an allergy claim must not rest on a guess."""
    k = key(name)
    return INDEX.get(k) or (INDEX.get(k[:-1]) if k.endswith("s") else None)


def ground(i: Ingredient) -> list[Substitute]:
    """Needs i["canonical"] and i["allergens"] already set.

    Drops a swap that is the original ingredient again, a repeat, or an allergy swap that still carries
    one of the original's allergens or that code doesn't recognise (it might contain anything).
    allergen_free_for is claimed only for recognised substitutes.
    """
    out, seen = [], {i["canonical"] or key(i["name"])}
    for s in i["substitutes"]:
        canon = exact_canonical(s["name"])
        found = allergens.of(canon)
        ident = canon or key(s["name"])
        if ident in seen or (s["for_allergy"] and (not canon or any(a in found for a in i["allergens"]))):
            continue
        seen.add(ident)
        free = [a for a in i["allergens"] if a not in found] if canon else []
        out.append({**s, "canonical": canon, "allergens": found, "allergen_free_for": free})
    return out[:MAX_SUBSTITUTES]
