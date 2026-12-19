"""Mistake rescue: checked fixes for common Indian-kitchen mistakes ("too salty", "I burnt the base").

The table is the source of truth: the model only picks and rephrases options that exist here, and may not add
amounts. Amounts are proportions ("a small piece", "a splash at a time, tasting"), so nothing is scaled and
nothing is invented. A fix that uses an ingredient the cook is allergic to is filtered out with the reason, never hidden
silently and never blocking the other options. These are suggestions from general cooking knowledge, not from Paati's video.
"""
import re

from andaaz import allergens

# problem id -> (label, pattern of how cooks say it: English plus cheap romanised / native Hindi and Tamil)
PROBLEMS: dict[str, tuple[str, str]] = {
    "salty": ("too salty", r"too (much )?salt|salty|over-?salt|too much of salt|uppu (athigam|jaasthi|kooda)|namak (zyada|jyada|tez)"
                           r"|नमक (ज़्यादा|ज्यादा|तेज़|तेज)|உப்பு (அதிகம்|கூடு)"),
    "sweet": ("too sweet", r"too sweet|over-?sweet|too much (sugar|jaggery)|(sugar|jaggery|vellam) (is )?too much"
                           r"|(meetha|mitha) (zyada|jyada)|मीठा (ज़्यादा|ज्यादा)|இனிப்பு (அதிகம்|கூடு)"),
    "spicy": ("too spicy", r"too (spicy|hot|much (chilli|chili|chile|pepper|masala))|chil+i.*too much|added too much (chilli|chili)"
                           r"|(teekha|tikha|teekhi|tikhi|khaaram|karam|kaaram) (zyada|jyada|athigam)|तीखा|झाल|காரம்"),
    "runny": ("too runny", r"runny|watery|too thin|too much water|too liquid|not thick|(paani|thanni) (zyada|jyada|athigam)"
                           r"|पतला|पानी ज़्यादा|தண்ணியா|தண்ணீர் அதிகம்|நீர்த்து"),
    "thick": ("too thick", r"too thick|too dry|gone dry|dried up|too dense|too stiff|गाढ़ा|सूख|கெட்டி|வறண்"),
    "burnt": ("burnt", r"burn[t]?|burned|charred|stuck (to|on) the (bottom|pan|pot)|smell(s)? of burn|जला|தீய்|கருகி|அடிப்பிடி"),
    "lumps": ("lumps", r"lump|clump|not smooth|uneven|गुठली|गांठ|கட்டி"),
    "undercooked": ("undercooked", r"under-?cooked|not (fully |properly )?cooked|still (raw|hard)|too hard|half[- ]cooked|crunchy"
                                   r"|कच्चा|सख्त|வேகவில்லை|வேகல"),
    "overcooked": ("overcooked or mushy", r"over-?cooked|mushy|mashed up|too soft|gone soft|turned to paste|गल|குழைந்|குழைஞ்"),
    "split": ("split or curdled", r"split|curdl|separated|broke|cut the milk|फट|திரிந்|திரிஞ்"),
    "bland": ("bland", r"bland|tasteless|no taste|flat|needs more (salt|taste|flavour|flavor)|not enough (salt|flavour|flavor)"
                       r"|फीका|சுவை (இல்ல|இல்லை)|சப்"),
    "sour": ("too sour", r"too (sour|tangy)|too much (tamarind|lemon|lime|tomato|curd)|khatta|खट्टा|புளிப்பு"),
    "oily": ("too oily", r"too (oily|greasy)|too much (oil|ghee)|swimming in oil|तेल ज़्यादा|எண்ணெய் (அதிகம்|கூடு)"),
}
_PATTERNS = {k: re.compile(p, re.I) for k, (_, p) in PROBLEMS.items()}

# (id, why, suits, caution, uses, needs_stove, minutes, do). `uses`: canonical ingredients the fix brings in,
# checked against the recipe's allergens by andaaz.allergens. `minutes` is a rough working time, None if open-ended.
OPTIONS: list[dict] = [
    # too salty
    dict(id="salty.dilute", do="Add a little hot water at a time and simmer, tasting after each splash.",
         why="More liquid spreads the same salt over more food.", suits="gravy, dal, sambar, rasam, soup", caution="Thinner food: simmer a little longer to thicken it again, and taste the spices.", uses=(), needs_stove=True, minutes=5),
    dict(id="salty.base", do="Make more of the plain, unsalted base (plain rice, dal or cooked vegetables) and mix it in.",
         why="The extra unsalted food shares the salt.", suits="rice dishes, dal, dry curries, upma, pongal", caution=None, uses=(), needs_stove=True, minutes=15),
    dict(id="salty.potato", do="Simmer a peeled piece of potato in it for a few minutes, then take it out.",
         why="A potato soaks up a little of the salty liquid.", suits="gravy, dal, sambar", caution="Helps only a little: dilution works better. Take the potato out; it is now salty.", uses=(), needs_stove=True, minutes=10),
    dict(id="salty.balance", do="Add a few drops of lemon (or tamarind water) and a tiny pinch of jaggery, tasting each time.",
         why="Sour and sweet make saltiness less noticeable; they do not remove salt.", suits="gravy, dal, dry curries", caution="Go very little by little: it is easy to overshoot.", uses=(), needs_stove=False, minutes=2),
    dict(id="salty.coconut", do="Stir in a little coconut milk or ground coconut.",
         why="Coconut mellows the salt and adds body.", suits="kurma, kootu, poriyal, South Indian gravies", caution="Changes the taste; keep it little.", uses=(), needs_stove=True, minutes=5),
    dict(id="salty.curd", do="Stir in a spoon of plain curd and taste.",
         why="Curd softens salty and spicy food.", suits="gravy, raita-style dishes, rice", caution="Add off the heat and stir well so it does not split.", uses=("curd",), needs_stove=False, minutes=2),
    dict(id="salty.serve", do="Serve with extra plain rice, roti or idli.",
         why="Plain food balances a salty dish on the plate.", suits="any dish", caution=None, uses=(), needs_stove=False, minutes=0),
    # too sweet
    dict(id="sweet.base", do="Add more of the unsweetened base (plain cooked rice, dal or semolina) in small amounts.",
         why="More unsweetened food shares the sugar.", suits="pongal, kesari, payasam, halwa, rice dishes", caution="Warm it first and mix gently; taste after each addition.", uses=(), needs_stove=True, minutes=10),
    dict(id="sweet.salt_lemon", do="Add a tiny pinch of salt and a few drops of lemon, tasting each time.",
         why="Salt and sourness sharpen the flavour so sweetness feels lighter.", suits="any sweet dish, sweet gravy", caution="A pinch only: salt is easy to overdo.", uses=(), needs_stove=False, minutes=2),
    dict(id="sweet.milk", do="Loosen with a little hot milk and cook a few minutes more.",
         why="Milk dilutes the sweetness.", suits="payasam, kheer, pongal", caution="Milk changes the texture and shortens keeping time.", uses=("milk",), needs_stove=True, minutes=5),
    dict(id="sweet.water", do="Add a little hot water at a time and simmer, tasting.",
         why="More liquid spreads the sugar.", suits="payasam, rasam, sweet gravies", caution="The dish gets thinner.", uses=(), needs_stove=True, minutes=5),
    dict(id="sweet.serve", do="Serve in smaller portions with something plain or sour (plain rice, a sour pickle).",
         why="A plain or sour side balances a sweet dish.", suits="any sweet dish", caution=None, uses=(), needs_stove=False, minutes=0),
    # too spicy
    dict(id="spicy.coconut", do="Stir in grated coconut or a little coconut milk.",
         why="Fat and coconut soften the heat of chilli.", suits="gravy, kurma, kootu, poriyal", caution="Add little by little and taste.", uses=(), needs_stove=True, minutes=5),
    dict(id="spicy.curd", do="Stir in plain curd, cream or a little milk off the heat.",
         why="Milk fat binds the chilli heat.", suits="gravy, dal, rice dishes", caution="Add off the heat and stir to avoid splitting.", uses=("curd", "milk"), needs_stove=False, minutes=2),
    dict(id="spicy.base", do="Add more of the mild main ingredients (cooked potato, tomato, onion or plain dal) and a little water, then simmer.",
         why="More mild food shares the same chilli.", suits="gravy, dry curries, dal", caution="Adjust salt again after adding.", uses=(), needs_stove=True, minutes=15),
    dict(id="spicy.balance", do="Add a tiny pinch of jaggery and a few drops of lemon, tasting each time.",
         why="Sweet and sour make heat feel gentler.", suits="gravy, dal, chutney", caution="Very little at a time.", uses=(), needs_stove=False, minutes=2),
    dict(id="spicy.serve", do="Serve with plain rice, roti or cucumber to cool each bite.",
         why="Plain food dilutes the heat on the plate.", suits="any dish", caution=None, uses=(), needs_stove=False, minutes=0),
    # too runny
    dict(id="runny.simmer", do="Simmer uncovered on medium heat, stirring now and then, until it thickens.",
         why="Water cooks off and the gravy thickens.", suits="gravy, dal, sambar, kootu", caution="Watch the bottom; stir so it does not catch and burn. Salt gets stronger as it reduces.", uses=(), needs_stove=True, minutes=10),
    dict(id="runny.mash", do="Mash a few cooked pieces of dal, potato or vegetables against the side of the pot and stir them in.",
         why="Mashed starch thickens the liquid.", suits="dal, sambar, gravy, kootu", caution=None, uses=(), needs_stove=True, minutes=3),
    dict(id="runny.slurry", do="Mix a spoon of rice flour with cold water until smooth, stir it in slowly and simmer a few minutes.",
         why="Starch thickens the liquid.", suits="gravy, kurma, soup", caution="Never add flour dry: it forms lumps. Add a little, simmer, check, then add more only if needed.", uses=(), needs_stove=True, minutes=5),
    dict(id="runny.coconut", do="Stir in ground coconut paste and simmer a few minutes.",
         why="Ground coconut thickens and enriches gravy.", suits="kurma, kootu, South Indian gravies", caution="Changes the flavour; taste after.", uses=(), needs_stove=True, minutes=5),
    dict(id="runny.cashew", do="Stir in a spoon of ground cashew paste and simmer a few minutes.",
         why="Ground nuts thicken and enrich gravy.", suits="rich North Indian gravies, kurma", caution="Makes it richer; taste after.", uses=("cashew",), needs_stove=True, minutes=5),
    # too thick
    dict(id="thick.water", do="Add hot water a splash at a time, stirring, and bring it back to a simmer.",
         why="Loosens the dish.", suits="gravy, dal, sambar, upma, pongal", caution="Thinning dilutes salt and spice: taste again. Use hot, not cold, water.", uses=(), needs_stove=True, minutes=3),
    dict(id="thick.coconut", do="Loosen with a little coconut milk instead of water.",
         why="Keeps the richness while thinning.", suits="kurma, kootu, gravy", caution="Changes the taste a little.", uses=(), needs_stove=True, minutes=3),
    dict(id="thick.milk", do="Loosen with a little hot milk.",
         why="Keeps creaminess while thinning.", suits="kheer, payasam, pongal, creamy gravy", caution="Add slowly; milk can split in sour dishes.", uses=("milk",), needs_stove=True, minutes=3),
    # burnt
    dict(id="burnt.transfer", do="Switch the heat off. Do not scrape or stir the bottom. Spoon the unburnt top into a clean pot, leaving the burnt layer behind.",
         why="Stirring spreads the burnt taste through the whole dish.", suits="gravy, dal, rice, payasam, pongal", caution="Taste a little first: if the whole dish tastes burnt, it cannot be fixed; do not serve black bits. Let the hot burnt pot cool before handling.", uses=(), needs_stove=False, minutes=5),
    dict(id="burnt.mask", do="After moving it to a clean pot, taste; if there is a slight smoky taste, add a few drops of lemon and a tiny pinch of jaggery.",
         why="Sour and sweet cover a faint smoky taste.", suits="gravy, dal, sambar", caution="This only hides a faint taste.", uses=(), needs_stove=True, minutes=3),
    dict(id="burnt.tadka", do="If only the seasoning (tadka) burnt, do not use it: make a fresh one in a small pan and pour it over.",
         why="Burnt spices taste bitter and cannot be washed out.", suits="dal, sambar, rasam, chutney", caution="Keep the heat lower this time and take it off once the seeds pop.", uses=(), needs_stove=True, minutes=3),
    # lumps
    dict(id="lumps.whisk", do="Whisk hard, or blend briefly with a hand blender or push through a sieve.",
         why="Breaks up the lumps.", suits="dal, soup, sauces, kheer", caution="Let it cool a little before blending hot liquid, and keep the lid ajar.", uses=(), needs_stove=False, minutes=3),
    dict(id="lumps.steam", do="Cover and steam on the lowest heat so the lumps cook through, then break them with a fork or the back of a ladle.",
         why="Lumps of dry flour or semolina cook through in steam.", suits="upma, kesari, pongal, porridge", caution="Add a splash of hot water if it is dry.", uses=(), needs_stove=True, minutes=5),
    # undercooked
    dict(id="undercooked.simmer", do="Add a splash of hot water, cover and cook on low, checking by Paati's cue rather than the clock.",
         why="The food needs more heat and moisture.", suits="dal, rice, vegetables, gravy", caution="Kidney beans and other beans must be fully soft: never serve them undercooked.", uses=(), needs_stove=True, minutes=10),
    dict(id="undercooked.cooker", do="Close the cooker again and give it a few more whistles; open it only after the pressure has fully dropped.",
         why="Pressure cooks hard dal, rice and beans fastest.", suits="dal, rice, beans, chickpeas", caution="Never force the lid or lift the weight to hurry it.", uses=(), needs_stove=True, minutes=10),
    # overcooked
    dict(id="overcooked.reuse", do="Serve the soft dish as khichdi or a porridge-style dish, or mash it lightly and add a tadka.",
         why="Soft rice and dal are fine as a comfort dish.", suits="rice, dal, vegetables", caution=None, uses=(), needs_stove=True, minutes=5),
    dict(id="overcooked.spread", do="Spread mushy rice on a plate, let it cool and dry, and use it next day for lemon rice or tamarind rice.",
         why="Drying firms the grains up for a flavoured rice.", suits="rice", caution="Cool it quickly and refrigerate within a couple of hours; don't leave cooked rice out.", uses=(), needs_stove=False, minutes=30),
    dict(id="overcooked.sambar", do="Use over-soft dal for sambar, rasam or a dal soup.",
         why="Soft dal blends into a smooth base.", suits="dal", caution=None, uses=(), needs_stove=True, minutes=10),
    # split
    dict(id="split.blend", do="Take it off the heat and whisk hard or blend briefly until smooth.",
         why="Smooths a grainy split gravy; the taste stays fine.", suits="curd or milk gravy, kadhi, creamy gravy", caution="The texture may stay slightly grainy; the dish is still safe if it was fresh.", uses=("curd", "milk"), needs_stove=False, minutes=3),
    dict(id="split.strain", do="If milk split while making a sweet, strain the milk solids, press them into soft cheese and use them in another dish.",
         why="Split milk is simply fresh cheese.", suits="payasam, kheer, milk sweets", caution="Only if the milk was fresh.", uses=("milk",), needs_stove=False, minutes=15),
    dict(id="split.flour", do="Next time, whisk a little rice flour or gram flour into the curd before adding it, and keep the heat low. For now, stir gently on low heat.",
         why="Flour steadies curd against heat.", suits="kadhi, curd gravy", caution="Never boil it hard.", uses=("curd",), needs_stove=True, minutes=3),
    # bland
    dict(id="bland.salt", do="Add a tiny pinch of salt, stir, wait a minute and taste.",
         why="Salt brings out the flavour of everything else.", suits="any dish", caution="A pinch at a time: salt cannot be taken out.", uses=(), needs_stove=False, minutes=1),
    dict(id="bland.lemon", do="Add a few drops of lemon or tamarind water and taste.",
         why="A little sourness brightens flat food.", suits="dal, rice, gravy, poriyal", caution="Add off the heat for a fresher taste.", uses=(), needs_stove=False, minutes=1),
    dict(id="bland.tadka", do="Make a fresh tadka (mustard, curry leaves, a dried chilli in hot oil) and pour it over.",
         why="Hot tempering adds aroma and depth.", suits="dal, sambar, rice, kootu, curd rice", caution="Take it off the heat once the seeds pop; burnt seasoning is bitter.", uses=("mustard seeds",), needs_stove=True, minutes=4),
    dict(id="bland.spice", do="Fry a small pinch of the recipe's own spice powder in hot oil for a few seconds and stir it in.",
         why="Cooking spice in oil wakes up its flavour.", suits="gravy, dal, dry curries", caution="Cook the powder briefly; raw spice powder tastes harsh and burnt spice is bitter.", uses=(), needs_stove=True, minutes=3),
    # too sour
    dict(id="sour.jaggery", do="Add a tiny pinch of jaggery or sugar, tasting each time.",
         why="Sweetness evens out sourness.", suits="sambar, rasam, gravy, chutney", caution="A pinch at a time.", uses=(), needs_stove=False, minutes=1),
    dict(id="sour.dilute", do="Add a little hot water and a little more of the plain base (cooked dal or vegetables), then simmer.",
         why="Spreads the sourness over more food.", suits="sambar, rasam, dal, gravy", caution="Taste salt and spice again.", uses=(), needs_stove=True, minutes=8),
    dict(id="sour.coconut", do="Stir in a little coconut milk or ground coconut.",
         why="Coconut softens sour flavours.", suits="gravy, kurma, kootu", caution="Changes the taste a little.", uses=(), needs_stove=True, minutes=5),
    # too oily
    dict(id="oily.skim", do="Let it settle for a minute, then lift the oil off the top with a spoon, or dab with a clean paper towel.",
         why="Oil floats on top of gravy.", suits="gravy, sambar, dal", caution="Keep the colourful oil if it carries flavour; remove only the extra.", uses=(), needs_stove=False, minutes=2),
    dict(id="oily.chill", do="Cool it, chill it in the fridge and lift the set fat off the top, then reheat.",
         why="Cold fat sets and lifts off.", suits="gravy, dal, sambar", caution="Reheat until steaming hot all through.", uses=(), needs_stove=True, minutes=30),
]
BY_ID = {o["id"]: o for o in OPTIONS}

NOTE = {"en": "Taste and add a little at a time: you can always add more, you cannot take it out.",
        "hi": "चखते जाइए और थोड़ा-थोड़ा डालिए: बाद में और डाल सकते हैं, निकाल नहीं सकते।",
        "ta": "சுவைத்துப் பார்த்து கொஞ்சம் கொஞ்சமாகச் சேருங்கள்: பிறகு சேர்க்கலாம், எடுக்க முடியாது."}
DISCLOSURE = {"en": "Suggestion, not from Paati's video.", "hi": "सुझाव, पाटी के वीडियो से नहीं।",
              "ta": "ஆலோசனை, பாட்டியின் வீடியோவில் இல்லை."}
MAX_OPTIONS = 3
_DIGITS = re.compile(r"\d+")


def match(text: str) -> list[str]:
    """Problem ids the cook's words point to, in table order."""
    return [k for k, p in _PATTERNS.items() if p.search(text)]


def split_by_allergens(problem_ids: list[str], recipe_allergens: list[dict], allergic: bool) -> tuple[list[dict], list[dict]]:
    """(usable options, [{id, do, why}] filtered out) for these problems; every option when `problem_ids` is empty.
    `recipe_allergens` is the recipe's `allergens` summary; an option is filtered when allergic and it uses one of them."""
    avoid = {a["allergen"] for a in recipe_allergens} if allergic else set()
    usable, filtered = [], []
    for o in OPTIONS:
        if problem_ids and o["id"].split(".")[0] not in problem_ids:
            continue
        hit = sorted({a for u in o["uses"] for a in allergens.of(u) if a in avoid})
        if hit:
            filtered.append({"id": o["id"], "do": o["do"], "why": f"Uses {', '.join(o['uses'])} ({', '.join(hit)}), which is an allergen in this recipe."})
        else:
            usable.append(o)
    return usable, filtered


def _grounded(text: str, option: dict) -> bool:
    """Every number in the model's words is one the table already has for this option."""
    known = set(_DIGITS.findall(" ".join(str(option[k] or "") for k in ("do", "why", "caution"))))
    return set(_DIGITS.findall(text)) <= known


def choose(raw, usable: list[dict]) -> list[dict]:
    """The model's picks that exist in `usable` (max 3, no repeats), with its wording when it adds no numbers; else the
    table's English. With no valid pick, the first two usable options."""
    by_id = {o["id"]: o for o in usable}
    picks = []
    for p in (raw.get("options") if isinstance(raw, dict) else None) or []:
        o = by_id.get(p.get("id")) if isinstance(p, dict) and isinstance(p.get("id"), str) else None
        if not o or any(o["id"] == q["id"] for q, _ in picks):
            continue
        words = {k: str(p.get(k) or "").strip() for k in ("text", "why", "caution")}
        ok = all(_grounded(w, o) for w in words.values()) and words["text"]
        picks.append((o, words if ok else {"text": o["do"], "why": o["why"], "caution": o["caution"] or ""}))
    picks = picks[:MAX_OPTIONS] or [(o, {"text": o["do"], "why": o["why"], "caution": o["caution"] or ""}) for o in usable[:2]]
    return [{"id": o["id"], "text": w["text"], "why": w["why"], "caution": w["caution"] or (o["caution"] if w["text"] == o["do"] else ""),
             "suits": o["suits"], "needs_stove": o["needs_stove"], "minutes": o["minutes"]} for o, w in picks]
