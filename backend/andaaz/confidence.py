"""How sure we are of an ingredient's amount, 0..1. Below ASK_BELOW the cook is asked.

Base, by where the number came from:
    confirmed by the cook (or her answer)          1.0   (final, nothing added)
    no number at all (unresolved)               0.0   (final, nothing added)
    exact, she said it                          0.85
    exact, label on screen                      0.75  (a packet size is not always the amount used)
    exact, other (model saw it in the video)    0.7
    family measure (her katori, her glass)      0.7
    household vessel range (spoon, ladle...)    0.5
    table range for a by-eye phrase (konjam)    0.4
Evidence:
    amount quote verified in the transcript     +0.1
    amount quote given but not found            -0.1  (likely invented)
    a frame showing it (frame_s)                +0.05
Caps: 0.95 for anything not confirmed; 0.3 for "to taste" (always asked anyway).
"""
from andaaz.measures import HOUSEHOLD
from andaaz.schema import Ingredient

ASK_BELOW = 0.6
QUOTE_BONUS, QUOTE_PENALTY, FRAME_BONUS = 0.1, 0.1, 0.05
UNCONFIRMED_CAP, TO_TASTE_CAP = 0.95, 0.3
EXACT = {"speech": 0.85, "screen": 0.75}
EXACT_OTHER, FAMILY, VESSEL, TABLE_RANGE = 0.7, 0.7, 0.5, 0.4


def score(ingredient: Ingredient, verified_quote: bool) -> float:
    a = ingredient["amount"]
    if a["confirmed"] or a["source"] == "paati":
        return 1.0
    if a["min"] is None:
        return 0.0
    if a["phrase_key"] == "exact":
        s = EXACT.get(a["source"], EXACT_OTHER)
    elif a["source"] == "family":
        s = FAMILY
    elif a["phrase_key"] in HOUSEHOLD:
        s = VESSEL
    else:
        s = TABLE_RANGE
    if verified_quote:
        s += QUOTE_BONUS
    elif a["quote"]:
        s -= QUOTE_PENALTY
    if a["frame_s"] is not None:
        s += FRAME_BONUS
    s = min(s, TO_TASTE_CAP if a["to_taste"] else UNCONFIRMED_CAP)
    return round(s, 2)
