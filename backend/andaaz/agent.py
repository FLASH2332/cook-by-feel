"""Checks for what the sous-chef's tools bring in. Web results, YouTube links, memory words and the model's dish
verdict are data: shaped, length-limited and validated here, never trusted or rendered as HTML."""
import re
import urllib.parse

MAX_RESULTS, MAX_SNIPPET, MAX_TITLE, MAX_ANSWER, MAX_QUERY = 5, 300, 120, 500, 200
YT_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be"}
YT_ID = re.compile(r"[A-Za-z0-9_-]{11}")
VERDICTS = ("looks_right", "not_yet", "problem", "cant_tell")
MAX_LINE = 400


def _clip(value, n: int) -> str:
    return re.sub(r"\s+", " ", value).strip()[:n] if isinstance(value, str) else ""


def web_url(url) -> str | None:
    p = urllib.parse.urlsplit(url) if isinstance(url, str) else None
    return url[:500] if p and p.scheme in ("http", "https") and p.netloc and len(url) <= 500 else None


def shape_search(data) -> dict:
    """{answer, results: [{title, url, snippet}]} from a Tavily-style response, at most MAX_RESULTS."""
    data = data if isinstance(data, dict) else {}
    out = []
    for r in data.get("results") or []:
        url = web_url(r.get("url")) if isinstance(r, dict) else None
        if url:
            out.append({"title": _clip(r.get("title"), MAX_TITLE) or url, "url": url, "snippet": _clip(r.get("content"), MAX_SNIPPET)})
    return {"answer": _clip(data.get("answer"), MAX_ANSWER), "results": out[:MAX_RESULTS]}


def youtube_id(url) -> str | None:
    """The 11-character id of a real YouTube watch, shorts or youtu.be link, else None."""
    if not isinstance(url, str):
        return None
    p = urllib.parse.urlsplit(url.strip())
    if p.scheme not in ("http", "https") or p.hostname not in YT_HOSTS:
        return None
    if p.hostname.endswith("youtu.be"):
        cand = p.path.removeprefix("/")
    elif p.path == "/watch":
        cand = (urllib.parse.parse_qs(p.query).get("v") or [""])[0]
    elif p.path.startswith("/shorts/"):
        cand = p.path.removeprefix("/shorts/")
    else:
        return None
    return cand if YT_ID.fullmatch(cand) else None


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) > 2}


def matches(item: dict, q: str) -> bool:
    """Any word of q in the item's question or reply (no q: everything)."""
    want = words(q)
    return not want or bool(want & words(f"{item.get('question', '')} {item.get('reply', '')}"))


def dish_check(raw) -> dict | None:
    """The model's dish verdict rebuilt from known fields; None if it has no valid verdict."""
    if not isinstance(raw, dict) or raw.get("verdict") not in VERDICTS:
        return None
    out = {"verdict": raw["verdict"]}
    for k in ("see", "compare", "advice"):
        out[k] = _clip(raw.get(k), MAX_LINE)
    out["problem"] = _clip(raw.get("problem"), 80) or None
    if not out["see"] and not out["advice"]:
        return None
    return out


LIMITS = {"en": "A photo can't show taste, or whether meat, eggs or rice are cooked through safely. Check by taste, texture and temperature.",
          "hi": "फ़ोटो से स्वाद या यह नहीं पता चलता कि माँस, अंडे या चावल अंदर तक सुरक्षित पके हैं। स्वाद, बनावट और तापमान से जाँचें।",
          "ta": "புகைப்படத்தால் சுவையையோ, இறைச்சி, முட்டை, சாதம் உள்ளே பாதுகாப்பாக வெந்ததா என்பதையோ சொல்ல முடியாது. சுவை, பதம், வெப்பநிலையால் சரிபாருங்கள்."}
