"""Groceries: what a recipe needs, what to leave out, which product fits, and how to change a cart safely.

Pure code. The Swiggy and model calls live in handlers/. Product names are untrusted text: they are only
compared and shown, never obeyed.
"""
import math
import re

from andaaz import allergens, names, scaling, units
from andaaz.units import COUNT_UNITS, DENSITY, PIECE_G

MAX_NAME = 120
MAX_QTY = 20          # packs of one product


# ---- the cart: read it, merge into it, report what happened ------------------------------------------------------

def parse_cart(data) -> dict[str, dict]:
    """get_cart's data -> {spinId: {skuId, quantity, name}}. ValueError if the shape is not what we know."""
    if not isinstance(data, dict):
        raise ValueError("cart")
    items = data.get("items")
    if items is None and data.get("cartAbsent") is True:
        items = []
    if not isinstance(items, list):
        raise ValueError("cart")
    out: dict[str, dict] = {}
    for i in items:
        spin, sku, qty = (i.get("spinId"), i.get("skuId"), i.get("quantity")) if isinstance(i, dict) else (None,) * 3
        if not (isinstance(spin, str) and spin and isinstance(sku, str) and sku and type(qty) is int and qty >= 0):
            raise ValueError("cart")
        row = out.setdefault(spin, {"skuId": sku, "quantity": 0, "name": clean(i.get("itemName"))})
        row["quantity"] += qty
    for i in data.get("unserviceableItems") or []:   # listed apart from items: leaving them out would delete them
        if isinstance(i, dict) and i.get("spinId") and i["spinId"] not in out and i.get("skuId") and type(i.get("quantity")) is int:
            out[i["spinId"]] = {"skuId": i["skuId"], "quantity": i["quantity"], "name": clean(i.get("itemName"))}
    return out


def merge(cart: dict, ledger: dict, desired: dict) -> list[dict]:
    """The whole list to send to update_cart (it replaces the cart): everything the person has, plus ours.
    ledger = what we added earlier (spinId -> quantity), so running twice gives the same cart; desired = what we want
    now (spinId -> {skuId, quantity}). Our earlier part is taken out first, then the wanted part put in."""
    final = []
    for spin in dict.fromkeys([*cart, *ledger, *desired]):
        have = cart.get(spin, {}).get("quantity", 0)
        qty = max(0, have - ledger.get(spin, 0)) + desired.get(spin, {}).get("quantity", 0)
        if qty > 0:
            final.append({"spinId": spin, "skuId": (cart.get(spin) or desired[spin])["skuId"], "quantity": qty})
    return final


def earlier(ledger: dict, desired: dict) -> dict:
    """The part of what we added before that this run replaces: the same products only. Another recipe's items stay."""
    return {spin: q for spin, q in ledger.items() if spin in desired}


def report(before: dict, ledger: dict, after: dict, desired: dict) -> tuple[list[dict], dict]:
    """After the update: per wanted product what really went in (added / capped / out_of_stock), and the new ledger."""
    rows, new = [], {}
    for spin, want in desired.items():
        base = max(0, before.get(spin, {}).get("quantity", 0) - ledger.get(spin, 0))
        got = max(0, min(want["quantity"], after.get(spin, {}).get("quantity", 0) - base))
        rows.append({"spinId": spin, "name": want.get("name", ""), "wanted": want["quantity"], "got": got,
                     "status": "added" if got >= want["quantity"] else "capped" if got else "out_of_stock"})
        if got:
            new[spin] = got
    return rows, new


# ---- text from outside ---------------------------------------------------------------------------------------------

def clean(text, limit: int = MAX_NAME) -> str:
    """A product or user text made safe to show: one line, no control characters, limited length."""
    return " ".join(re.sub(r"[\x00-\x1f\x7f<>]", " ", str(text or "")).split())[:limit]


def _words(text: str) -> list[str]:
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in names.key(text).split()]


# ---- what to buy ---------------------------------------------------------------------------------------------------

def _qty(ing: dict) -> tuple[float | None, str | None]:
    a = ing["amount"]
    if a.get("metric_unit") and (a.get("metric_max") or a.get("metric_min")):
        return a["metric_max"] or a["metric_min"], a["metric_unit"]
    if a.get("unit") and units._unit(a["unit"]) in COUNT_UNITS and (a.get("max") or a.get("min")):
        return a["max"] or a["min"], "pc"
    return None, None


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", names.key(text)).strip("-")[:40] or "item"


def needs(recipes: list[tuple[dict, int]]) -> list[dict]:
    """[(recipe, servings)] -> one line per ingredient: {id, name, locals, qty, unit, amount, swaps}.
    Servings other than the recipe's are scaled with scaling.scale; water is dropped; same names are added up."""
    lines: dict[str, dict] = {}
    for recipe, servings in recipes:
        r = recipe if servings == recipe["servings"] else scaling.scale(recipe, servings)
        for ing in r["ingredients"]:
            name = ing["canonical"] or names.key(ing["name"])
            if name == "water":
                continue
            qty, unit = _qty(ing)
            line = lines.setdefault(name, {"id": slug(name), "name": name, "locals": [], "qty": 0.0, "unit": unit,
                                           "phrases": [], "swaps": [], "known": True, "forms": []})
            line["locals"] += [clean(n, 40) for n in ing.get("local_names", []) if clean(n, 40) not in line["locals"]]
            line["swaps"] += [clean(s["name"], 40) for s in ing.get("substitutes", []) if clean(s["name"], 40) not in line["swaps"]]
            line["forms"].append(names.key(ing["name"]))
            if qty is None or (line["unit"] and unit != line["unit"]):
                line["known"] = False
            else:
                line["unit"], line["qty"] = unit, line["qty"] + qty
            if ing["amount"].get("phrase"):
                line["phrases"].append(ing["amount"]["phrase"])
    out = []
    for line in lines.values():
        qty = round(line["qty"], 1) if line["known"] and line["unit"] else None
        out.append({"id": line["id"], "name": line["name"], "locals": line["locals"][:3], "forms": line["forms"][:3],
                    "qty": qty, "unit": line["unit"] if qty else None,
                    "amount": units.fmt_metric(qty, qty, line["unit"]) if qty and line["unit"] != "pc"
                    else (f"{qty:g} pieces" if qty else (line["phrases"] or ["as needed"])[0]),
                    "swaps": line["swaps"][:3]})
    return out


STOP = {"i", "we", "have", "got", "already", "at", "home", "no", "not", "without", "avoid", "allergic", "allergy", "to",
        "the", "a", "an", "some", "any", "my", "our", "skip", "leave", "out", "dont", "don't", "do", "need", "need.",
        "want", "if", "possible", "please", "prefer", "is", "are", "can't", "cant", "eat", "with", "of", "and"}
ALLERGY_WORDS = {"nut": "tree nuts", "dairy": "milk", "lactose": "milk", "gluten": "gluten", "wheat": "gluten"}
AVOID_CUES = ("no ", "without", "avoid", "allerg", "can't eat", "cant eat", "don't want", "dont want", "not want")
SKIP_CUES = ("have", "got", "already", "skip", "leave out", "leave", "don't need", "dont need", "do not need", "at home",
             "out of")
PREFER_WORDS = {"organic", "unsalted", "brand", "fresh", "cold pressed", "cold-pressed", "whole", "low fat", "sugar free"}


def _terms(clause: str) -> list[str]:
    return [t for t in (" ".join(w for w in p.split() if w not in STOP) for p in re.split(r"\band\b|&|/", clause)) if t]


def _is(term: str, need: dict) -> bool:
    """Does a word the person typed mean this ingredient?"""
    t = names.canonical(term) or names.key(term)
    own = {need["name"], *(names.canonical(n) or names.key(n) for n in need["locals"])}
    return t in own or (len(t) > 3 and t in _words(need["name"]))


def hits(need: dict, avoid: list[str]) -> bool:
    """Is this ingredient one the person wants to avoid (by name, or by allergy group like nuts or dairy)?"""
    for term in avoid:
        if _is(term, need):
            return True
        group = ALLERGY_WORDS.get(_words(term)[0] if _words(term) else "", term)
        if any(group == a or group in a.split() for a in allergens.of(need["name"])):
            return True
    return False


def parse_leave_out(text: str, items: list[dict]) -> dict:
    """The keyword fallback for the free-text box: {skip: [need ids], prefer, avoid, notes}."""
    skip, prefer, avoid = [], [], []
    for clause in re.split(r"[,;.\n]+", text.lower().replace("'", "").replace("\u2019", "")):
        clause = names.key(clause)
        if not clause:
            continue
        found = [w for w in PREFER_WORDS if w in clause]
        prefer += [w for w in found if w not in prefer]
        rest = " ".join(w for w in clause.split() if w not in found)
        if any(c in f" {rest}" for c in AVOID_CUES):
            avoid += [t for t in _terms(rest) if t not in avoid]
        elif any(c in rest for c in SKIP_CUES) or " ".join(w for w in rest.split() if w not in STOP):
            terms = _terms(rest)
            if not any(c in rest for c in SKIP_CUES):
                terms = []   # a bare word with no cue is not an instruction
            skip += [n["id"] for n in items if any(_is(t, n) for t in terms) and n["id"] not in skip]
    return {"skip": skip, "prefer": prefer[:5], "avoid": [clean(a, 30) for a in avoid][:8], "notes": ""}


def check_leave_out(raw, items: list[dict]) -> dict:
    """The model's JSON, trusted for nothing: skip only names of real lines, short lists, short strings."""
    if not isinstance(raw, dict):
        raise ValueError("leave-out")
    ids = {n["id"] for n in items}
    pick = lambda key: [clean(x, 30) for x in raw.get(key) or [] if isinstance(x, str) and clean(x, 30)][:8]
    skip = [s for s in raw.get("skip") or [] if isinstance(s, str) and s in ids]
    # a model may give names instead of ids: accept a name that matches a line
    skip += [n["id"] for s in pick("skip") for n in items if _is(s, n) and n["id"] not in skip]
    return {"skip": list(dict.fromkeys(skip)), "prefer": pick("prefer")[:5], "avoid": pick("avoid"),
            "notes": clean(raw.get("notes"), 200)}


def at_home(items: list[dict], found: list[dict]) -> dict[str, str]:
    """A pantry photo's items (andaaz.pantry.found) -> {need id: 'have' | 'check'}; 'check' = not sure it is there."""
    out = {}
    for n in items:
        for f in found:
            if f["canonical"] == n["name"] or _is(f["canonical"], n):
                out[n["id"]] = "check" if f["confidence"] == "unsure" else "have"
    return out


# ---- finding the right product -------------------------------------------------------------------------------------

NOT_FOOD = {"puja", "pooja", "agarbatti", "incense", "soap", "shampoo", "lotion", "candle", "wick", "diya", "perfume",
            "cosmetic", "facewash", "haircare", "detergent", "toothpaste", "pet", "bath"}
SNACKS = {"biscuit", "cookie", "chip", "namkeen", "snack", "bar", "chocolate", "cake", "wafer", "rusk", "bhujia", "candy",
          "toffee", "noodle", "pizza", "flavoured", "flavored", "flavour", "flavor", "mix", "ready", "drink", "soda",
          "sweet", "ladoo", "laddu", "gift", "hamper", "combo", "bread", "ice"}
OTHER_FORMS = {"oil", "milk", "water", "cream", "juice", "butter", "paste", "syrup", "sauce", "pickle", "chutney", "soup",
               "flour", "curd", "vinegar", "essence", "extract", "shake", "lassi", "buttermilk"}
FORM_GROUPS = (("powder", "ground", "powdered", "podi"), ("whole", "seed", "block", "cube", "lump", "sabut", "stick"),
               ("roasted", "fried", "salted", "toasted", "puffed"), ("raw", "fresh", "unroasted"))
UNIT_TO = {"g": ("g", 1), "gm": ("g", 1), "gms": ("g", 1), "gram": ("g", 1), "grams": ("g", 1), "kg": ("g", 1000),
           "kgs": ("g", 1000), "ml": ("ml", 1), "l": ("ml", 1000), "ltr": ("ml", 1000), "litre": ("ml", 1000),
           "liter": ("ml", 1000), "litres": ("ml", 1000), "pc": ("pc", 1), "pcs": ("pc", 1), "piece": ("pc", 1),
           "pieces": ("pc", 1), "unit": ("pc", 1), "units": ("pc", 1), "no": ("pc", 1), "nos": ("pc", 1)}
_PACK = re.compile(r"(\d+(?:\.\d+)?)\s*(kgs?|gms?|grams?|g|ml|litres?|liters?|ltr|l|pcs?|pieces?|units?|nos?)\b", re.I)


def parse_pack(text: str) -> tuple[float, str] | None:
    """'500 g' -> (500, 'g'); '1 kg' -> (1000, 'g'); '2 x 500 ml' -> (1000, 'ml'); 'Pack of 6' -> (6, 'pc')."""
    t = str(text or "").lower()
    if m := re.search(r"(\d+)\s*[x×]\s*(\d+(?:\.\d+)?)\s*([a-z]+)", t):
        one = _PACK.match(f"{m.group(2)} {m.group(3)}")
        if one and one.group(2).lower() in UNIT_TO:
            unit, k = UNIT_TO[one.group(2).lower()]
            return int(m.group(1)) * float(m.group(2)) * k, unit
    if m := _PACK.search(t):
        unit, k = UNIT_TO[m.group(2).lower()]
        return float(m.group(1)) * k, unit
    if m := re.search(r"pack of (\d+)", t):
        return float(m.group(1)), "pc"
    return None


def need_amount(need: dict, pack_unit: str | None) -> float | None:
    """How much of the need, in the pack's unit (pieces become grams when we know a typical weight)."""
    qty, unit = need.get("qty"), need.get("unit")
    if not qty or not unit:
        return None
    if unit == pack_unit:
        return qty
    if unit == "pc" and pack_unit == "g" and need["name"] in PIECE_G:
        return qty * PIECE_G[need["name"]]
    if {unit, pack_unit} == {"g", "ml"} and need["name"] in DENSITY:   # ghee in a litre tin, oil by weight
        return qty / DENSITY[need["name"]] if pack_unit == "ml" else qty * DENSITY[need["name"]]
    return None


def packs_for(amount: float | None, size: float | None) -> int:
    """The fewest packs that cover the need. A pack that is 10 % short still counts (recipes are not that exact)."""
    if not amount or not size:
        return 1
    return max(1, math.ceil(round(amount / size, 6) - 0.1))


def flatten(data) -> list[dict]:
    """search_products data -> one row per variation: {product, brand, pack, price, mrp, image, spinId, skuId, inStock, max}."""
    rows = []
    products = data.get("products") if isinstance(data, dict) else None
    for p in products if isinstance(products, list) else []:
        if not isinstance(p, dict):
            continue
        for v in p.get("variations") if isinstance(p.get("variations"), list) else []:
            if not isinstance(v, dict) or not isinstance(v.get("spinId"), str) or not isinstance(v.get("skuId"), str):
                continue
            price = v.get("price") if isinstance(v.get("price"), dict) else {}
            num = lambda x: x if isinstance(x, (int, float)) and not isinstance(x, bool) else None
            image = v.get("imageUrl")
            rows.append({"name": clean(v.get("displayName") or p.get("displayName")),
                         "brand": clean(v.get("brandName") or p.get("brand"), 40),
                         "pack": clean(v.get("quantityDescription"), 40), "price": num(price.get("offerPrice")),
                         "mrp": num(price.get("mrp")), "spinId": v["spinId"][:80], "skuId": v["skuId"][:80],
                         "image": image if isinstance(image, str) and image.startswith("https://") and len(image) < 400 else None,
                         "inStock": bool(v.get("isInStockAndAvailable", p.get("inStock", True))) and p.get("isAvail", True) is not False,
                         "max": min(MAX_QTY, v["maxQuantity"]) if type(v.get("maxQuantity")) is int and v["maxQuantity"] > 0 else MAX_QTY})
    return rows


def queries(need: dict) -> list[str]:
    """What to type into Swiggy's search: the plain name first, then local names (jaggery, vellam, gud)."""
    alt = [a for a in names.SYNONYMS.get(need["name"], "").split("|") if a.isascii() and len(a) < 25][:2]
    return list(dict.fromkeys(q for q in [need["name"], *need["locals"], *alt] if q and q.isascii()))[:3]


def _group(words: list[str]) -> set[int]:
    return {i for i, g in enumerate(FORM_GROUPS) if any(w in g for w in words)}


def judge(need: dict, row: dict, avoid: list[str], prefer: list[str]) -> dict | None:
    """Score one product for one need, or None if it is the wrong kind of thing (or out of stock)."""
    words = _words(row["name"] + " " + row["brand"])
    ask = {w for n in [need["name"], *need["locals"], *need["forms"]] for w in _words(n)}
    if not row["inStock"] or set(words) & NOT_FOOD - ask or set(words) & SNACKS - ask or set(words) & OTHER_FORMS - ask:
        return None
    if any(set(_words(a)) <= set(words) for a in avoid if _words(a)):
        return None
    score = 0.0
    names_ = [need["name"], *need["locals"]]
    full = [n for n in names_ if _words(n) and set(_words(n)) <= set(words)]
    if not full:
        return None
    score += 5 if need["name"] in full else 3
    shown = _words(row["name"])
    if shown[: len(brand := _words(row["brand"]))] == brand:
        shown = shown[len(brand):]   # "Amul Pure Ghee": the brand is not part of what it is
    if shown[: len(_words(full[0]))] == _words(full[0]):
        score += 1   # the product is called the thing itself ("Ghee ..."), not "... Ghee Biscuits"
    want, got = _group(list(ask)), _group(words)
    if want and got:
        score += 1.5 if want & got else -3
    elif got & {2, 3}:
        score -= 3   # roasted, salted, fried: not what a recipe means unless it says so
    score += 2 * sum(1 for p in prefer if set(_words(p)) <= set(words))
    size = parse_pack(row["pack"]) or parse_pack(row["name"])
    amount = need_amount(need, size[1] if size else None)
    packs = min(packs_for(amount, size[0] if size else None), row["max"])
    if amount and size:
        waste = max(0.0, packs * size[0] - amount) / amount
        score -= min(waste, 3) + 0.3 * (packs - 1)
        if packs * size[0] < amount * 0.9:
            score -= 1   # capped below what is needed
    return {"score": round(score, 2), "packs": packs, "total": round(packs * row["price"], 2) if row["price"] is not None else None,
            "groups": sorted(got), "weak": need["name"] not in full or len(words) > len(_words(full[0])) + 5, **row}


def choose(need: dict, rows: list[dict], avoid: list[str], prefer: list[str]) -> dict:
    """{status: sure|ask|none, choices: [...best first], reason, weak}. Code decides; `weak` means the model may help."""
    cands = [c for r in rows if (c := judge(need, r, avoid, prefer))]
    cands.sort(key=lambda c: (-c["score"], c["total"] if c["total"] is not None else 1e9))
    seen, top = set(), []
    for c in cands:   # the same product in two listings is one choice
        if (c["spinId"]) not in seen:
            seen.add(c["spinId"])
            top.append(c)
    top = top[:4]
    for i, c in enumerate(top):
        c["idx"] = i
    if not top:
        return {"status": "none", "choices": [], "reason": "Nothing suitable was found in stock.", "weak": False}
    if hits(need, avoid):
        return {"status": "ask", "choices": top, "reason": "You asked to avoid this. Check it is right for you.", "weak": False}
    if len(top) > 1 and top[0]["score"] - top[1]["score"] < 1.5 and top[0]["groups"] != top[1]["groups"]:
        return {"status": "ask", "choices": top, "reason": "These are different kinds. Pick the one you want.", "weak": False}
    return {"status": "sure", "choices": top, "reason": "", "weak": top[0]["weak"]}
