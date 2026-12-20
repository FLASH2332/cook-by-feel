"""Words the cook says that general speech recognition misses, as custom vocabularies for Amazon Transcribe (and a
prompt for Whisper). Pure: built from andaaz.names aliases plus a fixed list of dishes and kitchen words.

Transcribe rules used here (Phrases list): a phrase has no spaces (words are joined with hyphens), at most 256
characters, a vocabulary at most 50 KB, and only characters of the vocabulary's language are allowed, so Hindi and Tamil
vocabularies hold native script only and the romanised spellings go in the en-IN vocabulary.
"""
import hashlib
import re

from andaaz.names import SYNONYMS

# What each vocabulary may contain: letters of its language (digits, danda and Tamil symbols left out) and hyphen.
CHARSET = {
    "en-IN": re.compile(r"[A-Za-z'\-]+"),
    "hi-IN": re.compile(r"[\u0900-\u0963\u0971-\u097F\-]+"),
    "ta-IN": re.compile(r"[\u0B80-\u0BE5\-]+"),
}
MAX_PHRASE, MAX_BYTES = 256, 50_000

FIXED = {
    "en-IN": ["konjam", "vellam", "katori", "mutthi", "thoda sa", "pasi paruppu", "nei", "uruli", "sakkarai pongal",
              "ven pongal", "sambar", "rasam", "payasam", "kozhukattai", "adhirasam", "idli", "dosa", "vadai",
              "kuzhambu", "poriyal", "kootu", "thalippu", "tadka", "chutney", "murukku", "paniyaram", "appalam",
              "perungayam", "karuveppilai", "kadugu", "chutki", "chimti", "kadai", "kadhai", "tawa"],
    "hi-IN": ["थोड़ा सा", "मुट्ठी", "कटोरी", "चुटकी", "गुड़", "घी", "खीर", "हलवा", "पोंगल", "सांभर", "रसम", "उपमा",
              "तड़का", "छौंक", "कढ़ाई", "पराठा", "खिचड़ी"],
    "ta-IN": ["கொஞ்சம்", "வெல்லம்", "கிண்ணம்", "கரண்டி", "சிட்டிகை", "கைப்பிடி", "உருளி", "சர்க்கரை பொங்கல்",
              "வெண் பொங்கல்", "சாம்பார்", "ரசம்", "பாயசம்", "கொழுக்கட்டை", "அதிரசம்", "வடை", "இட்லி", "தோசை",
              "குழம்பு", "பொரியல்", "கூட்டு", "முறுக்கு", "தாளிப்பு", "நெய்", "பாசிப் பருப்பு", "பணியாரம்"],
}
LANGUAGES = list(CHARSET)


def valid(language: str, phrase: str) -> bool:
    return len(phrase) <= MAX_PHRASE and bool(CHARSET[language].fullmatch(phrase))


def phrases(language: str) -> list[str]:
    """The vocabulary for one language: fixed words plus every alias of ours written in its script, hyphen-joined,
    sorted and without repeats. Entries with characters Transcribe would refuse are dropped."""
    words = [*FIXED[language], *(a for aliases in SYNONYMS.values() for a in aliases.split("|"))]
    out = {"-".join(w.lower().split()) for w in words}
    return sorted(p for p in out if valid(language, p))


def name(language: str) -> str:
    """Vocabulary name; the content hash means a changed list gets a new vocabulary instead of a stale one."""
    digest = hashlib.sha256("\n".join(phrases(language)).encode()).hexdigest()[:8]
    return f"andaaz-{language.lower()}-{digest}"


def whisper_prompt(limit: int = 60) -> str:
    """A short run of the cook's words to bias Whisper (initial_prompt), mixing all three languages."""
    return ", ".join(w for lang in LANGUAGES for w in FIXED[lang][:limit // 3])
