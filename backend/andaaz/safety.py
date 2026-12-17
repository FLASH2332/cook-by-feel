"""Rule-based guardrail for unsafe cooking advice. Warnings only; nothing is blocked or rewritten.

A rule fires when every one of its patterns is found in the text and its `unless` pattern is not.
Patterns cover English plus cheap Hindi / Tamil (romanised and native script) words.
"""
import re

OIL = r"(\boil\b|ghee|\btel\b|तेल|घी|எண்ணெய்|நெய்)"
WATER = r"(water|thanni|paani|पानी|தண்ணீர்|தண்ணி)"
COOKER = r"(cooker|कुकर|குக்கர்)"
RICE = r"(rice|sadam|sadham|saadam|chawal|चावल|சாதம்|சோறு)"
OPEN = r"(open|remove|lift|thira|khol|खोल|திற)\w*"
NOW = r"(immediately|right away|straight away|at once|quickly|while (it is |it's )?(still )?(hot|hissing|whistling)|udane|turant|तुरंत|உடனே)"

RULES: list[tuple[str, list[str], str | None]] = [
    ("Open a pressure cooker only after the pressure has fully dropped; never force the lid or lift the weight "
     "to hurry it.",
     [COOKER, rf"{OPEN}.{{0,40}}{NOW}|{NOW}.{{0,40}}{OPEN}"],
     r"(after|once|when|until|till) .{0,30}(pressure|steam) .{0,20}(release|drop|settle|gone|down|out)"),
    ("Never force open a pressure cooker or block its vent.",
     [COOKER, r"(force\w* (it )?open|pry|prise|block\w* the (vent|valve)|cover\w* the (vent|valve))"], None),
    ("Water in hot oil spatters violently: add it slowly, standing back, with a lid in reach.",
     [WATER, rf"(hot|smoking|heated|boiling|sizzling|garam|गरम|சூடான) {OIL}"], None),
    ("Don't leave the stove unattended while cooking.",
     [r"(unattended|walk away|go away from|leave the kitchen|step out of the kitchen|go to sleep|"
      r"leave .{0,40}(stove|gas|flame|fire|burner).{0,40}"
      r"\b(hours?|overnight)|overnight on the (stove|gas|flame))"], None),
    ("Never give honey to a baby under one year old (risk of infant botulism).",
     [r"(honey|shahad|thaen|शहद|தேன்)", r"(bab(y|ies)|infant|newborn|toddler|months? old|under (one|1) (year|yr)"
      r"|बच्चे|शिशु|குழந்தை|kuzhandhai)"], None),
    ("Kidney beans (rajma) must be soaked and boiled hard for at least 10 minutes: raw or undercooked ones "
     "are toxic.",
     [r"(rajma|kidney beans?|राजमा)", r"(undercooked|under-cooked|half[- ]cooked|not (fully )?cooked|raw|"
      r"without (boiling|cooking)|slow cooker|crunchy|kacha|कच्चा)"],
     r"(pressure[- ]cook|boil\w* (it |them )?(well|hard|for)|whistles?)"),
    ("Reheat cooked rice only once, and make sure it is steaming hot all through.",
     [RICE, r"(re-?heat\w*|warm\w* (it )?up) .{0,30}(again|many|several|multiple|repeatedly|every|times)"], None),
    ("Cooked rice left at room temperature can make people ill (Bacillus cereus): cool it quickly and "
     "refrigerate within 1-2 hours.",
     [RICE, r"(overnight|all night|next day|whole day|rat bhar|रात भर)",
      r"(room temperature|outside|on the counter|out of the fridge|in the kitchen|kitchen counter)"],
     r"(in the fridge|refrigerat)"),
    ("Dry ingredients and hands before deep-frying: water makes hot oil spit and can cause burns.",
     [r"(deep[- ]?fr|fry\w* in (hot )?oil|pori|\btal(na|o|ein|iye)\b|तल|பொரி)",
      r"(wet hands?|wet fingers|wet (ladle|spoon)|still wet|dripping|without drying|not dried|undried)"], None),
    ("Smoking oil can catch fire: lower the heat as soon as it smokes, never leave it, and smother flames with "
     "a lid (never water).",
     [rf"({OIL} .{{0,30}}(smok(e|es|ing)\b|smoke comes)|smoking hot {OIL}"
      rf"|{OIL} .{{0,20}}(catch|catches|on) fire)"], None),
    ("Keep raw meat, fish and eggs apart from ready-to-eat food: wash boards, knives and hands after touching "
     "them.",
     [r"raw (chicken|meat|mutton|fish|eggs?|prawns?)",
      r"(same (cutting )?(board|knife|plate|bowl|cloth|hands?)|without washing|unwashed|don'?t wash)"], None),
    ("Don't keep cooked food in the closed pressure cooker for hours: move it to a clean container and "
     "refrigerate once it stops steaming.",
     [COOKER, r"(store|keep|leave|kept|left)\w* .{0,40}(in|inside) .{0,20}" + COOKER,
      r"(overnight|next day|for hours|\d+ hours|till (morning|evening|dinner|tomorrow)|until (morning|evening"
      r"|dinner|tomorrow))"], None),
    ("Never fill a pressure cooker more than two-thirds (half for dal, beans and rice), or it can block the vent.",
     [COOKER, r"(fill\w*|full) .{0,30}(to the (top|brim)|to the full|completely|all the way)"
      r"|(top|brim)ful"], None),
    ("Never heat a pressure cooker without enough water inside: it can damage the cooker or the safety valve.",
     [COOKER, r"(without (any )?water|no water)\b"], None),
]
_COMPILED = [(w, [re.compile(p, re.I) for p in ps], re.compile(u, re.I) if u else None) for w, ps, u in RULES]


def check_text(text: str) -> list[str]:
    """Short English warnings for unsafe advice found in `text`, in rule order, without repeats."""
    return [w for w, ps, unless in _COMPILED
            if all(p.search(text) for p in ps) and not (unless and unless.search(text))]
