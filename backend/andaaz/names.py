"""Ingredient names in Tamil, Hindi and English (romanised or native script) to one English name."""
import unicodedata
from typing import Optional

# canonical -> aliases ("|"-separated). The canonical name is an alias of itself.
SYNONYMS = {
    "rice": "arisi|chawal|chaval|chaawal|sadam|sadham|saadam|soru|raw rice|pachai arisi|basmati|basmati rice"
            "|ponni rice|चावल|அரிசி|பச்சரிசி|சாதம்|சோறு",
    "moong dal": "pasi paruppu|pasiparuppu|payatham paruppu|payathamparuppu|moong|mung dal|moong daal|green gram dal"
                 "|split moong|मूंग दाल|मूँग दाल|பாசிப்பருப்பு|பாசி பருப்பு|பயத்தம் பருப்பு",
    "toor dal": "thuvaram paruppu|thuvar dal|tuvar dal|toor daal|arhar dal|arhar|तूर दाल|अरहर दाल"
                "|துவரம் பருப்பு|துவரம்பருப்பு",
    "urad dal": "ulundhu|ulundu|ulutham paruppu|urad|urad daal|black gram|उड़द दाल|उड़द|உளுந்து|உளுத்தம் பருப்பு",
    "chana dal": "kadalai paruppu|kadala paruppu|chana daal|bengal gram|चना दाल|கடலைப்பருப்பு|கடலை பருப்பு",
    "masoor dal": "masoor|masoor daal|red lentils|मसूर दाल|மசூர் பருப்பு",
    "chickpeas": "chana|kabuli chana|chole|chickpea|garbanzo|kondakadalai|kondai kadalai|vellai kondai kadalai"
                 "|छोले|काबुली चना|கொண்டைக்கடலை",
    "kidney beans": "rajma|rajmah|red kidney beans|kidney bean|राजमा|ராஜ்மா",
    "peanut": "verkadalai|nilakadalai|moongphali|mungfali|groundnut|groundnuts|peanuts|मूंगफली|வேர்க்கடலை|நிலக்கடலை",
    "jaggery": "vellam|gur|gud|goor|panai vellam|karupatti|palm jaggery|गुड़|गुड|வெல்லம்|கருப்பட்டி",
    "sugar": "sakkarai|sarkarai|cheeni|chini|shakkar|white sugar|चीनी|शक्कर|சர்க்கரை|சக்கரை",
    "honey": "thaen|theyn|shahad|madhu|शहद|தேன்",
    "ghee": "nei|ney|neyyi|desi ghee|clarified butter|घी|நெய்",
    "oil": "ennai|ennei|tel|cooking oil|refined oil|vegetable oil|sunflower oil|groundnut oil|तेल|எண்ணெய்",
    "sesame oil": "nallennai|nalla ennai|gingelly oil|til ka tel|til tel|तिल का तेल|நல்லெண்ணெய்",
    "coconut oil": "thengai ennai|thengai ennei|nariyal tel|nariyal ka tel|नारियल तेल|தேங்காய் எண்ணெய்",
    "mustard oil": "sarson ka tel|sarson tel|सरसों का तेल|கடுகு எண்ணெய்",
    "butter": "vennai|makhan|makkhan|मक्खन|வெண்ணெய்",
    "milk": "paal|doodh|dudh|दूध|பால்",
    "curd": "thayir|dahi|yogurt|yoghurt|दही|தயிர்",
    "paneer": "cottage cheese|पनीर|பனீர்",
    "coconut milk": "thengai paal|nariyal doodh|nariyal ka doodh|नारियल का दूध|தேங்காய் பால்",
    "coconut": "thengai|thenga|nariyal|grated coconut|thengai poo|नारियल|தேங்காய்",
    "salt": "uppu|namak|नमक|உப்பு",
    "water": "thanni|thanneer|tanni|paani|pani|jal|पानी|தண்ணீர்|தண்ணி",
    "cardamom": "elakkai|elaikai|yelakkai|elaichi|ilaichi|elachi|cardamom powder|इलायची|ஏலக்காய்",
    "cashew": "munthiri|mundhiri|munthiri paruppu|kaju|cashews|cashew nut|cashew nuts|काजू|முந்திரி|முந்திரிப்பருப்பு",
    "raisins": "kismis|kishmish|ularntha thratchai|dry grapes|raisin|किशमिश|உலர் திராட்சை|கிஸ்மிஸ்",
    "almond": "badam|badaam|almonds|बादाम|பாதாம்",
    "pistachio": "pista|pistachios|पिस्ता|பிஸ்தா",
    "cumin": "jeeragam|seeragam|jeera|zeera|cumin seeds|जीरा|சீரகம்",
    "black pepper": "milagu|kali mirch|kaali mirch|pepper|peppercorns|काली मिर्च|மிளகு",
    "mustard seeds": "kadugu|rai|sarson|mustard|राई|सरसों|கடுகு",
    "fenugreek": "vendhayam|venthayam|methi|methi seeds|मेथी|வெந்தயம்",
    "turmeric": "manjal|manjal podi|manjal thool|haldi|turmeric powder|हल्दी|மஞ்சள்|மஞ்சள் தூள்",
    "red chilli powder": "milagai podi|milagai thool|lal mirch|laal mirch|mirchi powder|chilli powder"
                         "|chili powder|लाल मिर्च|मिर्च पाउडर|மிளகாய் தூள்|மிளகாய்த்தூள்",
    "dried red chilli": "vara milagai|varamilagai|kaindha milagai|sukhi lal mirch|sabut lal mirch|red chilli"
                        "|red chillies|dry red chilli|dried red chillies|साबुत लाल मिर्च|வரமிளகாய்|காய்ந்த மிளகாய்",
    "green chilli": "pachai milagai|pachchai milagai|hari mirch|green chillies|green chili|हरी मिर्च|பச்சை மிளகாய்",
    "coriander leaves": "kothamalli|kothamalli ilai|kothamalli thazhai|dhania patta|hara dhania|cilantro|coriander"
                        "|धनिया पत्ता|हरा धनिया|கொத்தமல்லி|கொத்தமல்லி இலை",
    "coriander powder": "dhania powder|dhaniya powder|malli podi|malli thool|धनिया पाउडर|மல்லித்தூள்|மல்லி தூள்",
    "coriander seeds": "malli|dhania|dhaniya|sabut dhania|धनिया|மல்லி|தனியா",
    "curry leaves": "karuveppilai|kariveppilai|kadi patta|kari patta|curry patta|meetha neem|करी पत्ता|कढ़ी पत्ता"
                    "|கறிவேப்பிலை",
    "ginger": "inji|adrak|अदरक|இஞ்சி",
    "dry ginger": "sukku|chukku|saunth|sonth|सोंठ|சுக்கு",
    "garlic": "poondu|poondu pal|lehsun|lahsun|lasun|garlic cloves|लहसुन|பூண்டு",
    "onion": "vengayam|venkayam|pyaz|pyaaz|kanda|chinna vengayam|shallots|small onion|sambar onion|onions"
             "|प्याज|வெங்காயம்|சின்ன வெங்காயம்",
    "tomato": "thakkali|tamatar|tomatoes|टमाटर|தக்காளி",
    "potato": "urulaikizhangu|urulai kizhangu|aloo|alu|potatoes|आलू|உருளைக்கிழங்கு",
    "tamarind": "puli|imli|इमली|புளி",
    "asafoetida": "perungayam|hing|heeng|hingu|हींग|பெருங்காயம்",
    "wheat flour": "godhumai maavu|gothumai mavu|godhumai mavu|atta|aata|chapati flour|whole wheat flour"
                   "|आटा|गेहूं का आटा|கோதுமை மாவு",
    "maida": "all purpose flour|refined flour|plain flour|maida maavu|मैदा|மைதா",
    "semolina": "rava|ravai|rawa|sooji|suji|bombay rava|रवा|सूजी|ரவை|ரவா",
    "gram flour": "besan|kadalai maavu|kadalai mavu|chickpea flour|बेसन|கடலை மாவு",
    "rice flour": "arisi maavu|arisi mavu|chawal ka atta|चावल का आटा|அரிசி மாவு",
    "cinnamon": "pattai|lavangapattai|dalchini|dalchinni|दालचीनी|பட்டை|லவங்கப்பட்டை",
    "clove": "kirambu|krambu|lavang|laung|cloves|लौंग|கிராம்பு",
    "bay leaf": "biryani ilai|tej patta|tejpatta|bay leaves|तेज पत्ता|பிரியாணி இலை",
    "fennel": "sombu|saunf|sounf|fennel seeds|सौंफ|சோம்பு",
    "saffron": "kungumapoo|kungumappu|kesar|zafran|केसर|குங்குமப்பூ",
    "edible camphor": "pachai karpooram|pacha karpooram|bhimseni kapur|பச்சை கற்பூரம்",
    "nutmeg": "jathikkai|jaiphal|जायफल|ஜாதிக்காய்",
    "garam masala": "गरम मसाला|கரம் மசாலா",
    "sambar powder": "sambar podi|sambar masala|சாம்பார் பொடி|சாம்பார் தூள்",
    "poha": "aval|avalakki|flattened rice|beaten rice|पोहा|அவல்",
    "vermicelli": "semiya|semiyan|sevai|seviyan|सेवइयां|சேமியா",
    "lemon": "elumichai|elumichampazham|nimbu|neembu|lime|lemon juice|नींबू|எலுமிச்சை",
    "mint": "pudina|pudhina|पुदीना|புதினா",
    "carrot": "gajar|carrots|गाजर|கேரட்",
    "peas": "pattani|matar|mattar|green peas|मटर|பட்டாணி",
    "spinach": "keerai|palak|पालक|கீரை",
    "brinjal": "kathirikai|baingan|eggplant|aubergine|बैंगन|கத்தரிக்காய்",
    "okra": "vendakkai|bhindi|ladies finger|lady s finger|भिंडी|வெண்டைக்காய்",
    "egg": "muttai|anda|ande|eggs|अंडा|முட்டை",
    "sesame seeds": "ellu|til|white sesame|sesame|तिल|எள்ளு|எள்",
    "soy sauce": "soya sauce",
    "fish": "meen|machli|machhli|मछली|மீன்",
    "prawns": "eral|jhinga|shrimp|shrimps|prawn|झींगा|இறால்",
    "chicken": "kozhi|murgh|murgi|चिकन|मुर्गा|கோழி|சிக்கன்",
    "mutton": "aattu kari|goat meat|lamb|मटन|மட்டன்",
}


def key(text: str) -> str:
    """Casefold, drop accents on Latin letters (Indic vowel signs stay), punctuation to spaces."""
    out, base = [], ""
    for c in unicodedata.normalize("NFKD", text.casefold()):
        if unicodedata.combining(c):
            if base.isascii():
                continue
        else:
            base = c
        out.append(c if unicodedata.category(c)[0] in "LMN" else " ")
    return " ".join(unicodedata.normalize("NFC", "".join(out)).split())


INDEX = {key(alias): canon for canon, aliases in SYNONYMS.items() for alias in (canon, *aliases.split("|"))}


def canonical(name: str, local_names: list[str] = ()) -> Optional[str]:
    """Exact alias match on any of the names first, then the longest alias found as whole words."""
    keys = [key(n) for n in (name, *local_names)]
    for k in keys:
        if k in INDEX:
            return INDEX[k]
        if k.endswith("s") and k[:-1] in INDEX:
            return INDEX[k[:-1]]
    found = [a for k in keys for a in INDEX if f" {a} " in f" {k} "]
    return INDEX[max(found, key=len)] if found else None


SCRIPTS = {"hi": "DEVANAGARI", "ta": "TAMIL"}


def native(name: str, local_names: list[str] = ()) -> dict[str, str]:
    """{"hi": ..., "ta": ...}: the ingredient's name in each script, from this table, else from what was said."""
    canon = canonical(name) or canonical(name, local_names)
    known = SYNONYMS.get(canon, "").split("|") + list(local_names)
    found = {lang: next((n for n in known if n and unicodedata.name(n[0], "").startswith(script)), None)
             for lang, script in SCRIPTS.items()}
    return {lang: n for lang, n in found.items() if n}
