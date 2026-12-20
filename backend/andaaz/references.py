"""What an ingredient or utensil looks like: free-licensed pictures from Wikimedia Commons, with attribution.

Commons' MediaWiki API needs no key; Wikimedia's policy asks for a descriptive User-Agent (no contact email
of the user's is sent). One search request returns the files with their thumbnail and licence metadata.
"""
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from html import unescape

from andaaz import names

API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "Andaaz/0.1 (hackathon demo; recipe app)"
KINDS = ("ingredient", "utensil")
MAX_Q = 60
LIMIT = 4
THUMB_PX = 320
# Everyday things nobody needs a picture of; skipped by the optional prefetch.
COMMON = {"water", "salt", "sugar", "oil", "rice", "milk", "onion", "tomato", "potato", "garlic", "ginger",
          "lemon", "ladle", "spoon", "knife", "bowl", "plate", "pan", "pot", "stove", "cup", "glass"}
CATEGORIES_SKIPPED = ("liquid", "salt")
MAX_PREFETCH = 12


# Where each kind of thing is filed on Commons: "pan" alone finds chimpanzees (Pan troglodytes) and a Greek god.
SHELF = {"utensil": "Kitchenware", "ingredient": "Food ingredients"}


# Bare words that mean something else, or too much, on their own.
PLAIN = {"pan": "frying pan", "pot": "cooking pot", "cooker": "pressure cooker"}
BUSY_WAIT_S = 2


def search_url(q: str) -> str:
    params = {"action": "query", "format": "json", "formatversion": "2", "generator": "search",
              "gsrsearch": f"{q} filetype:bitmap", "gsrnamespace": "6", "gsrlimit": str(LIMIT),
              "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": str(THUMB_PX),
              "iiextmetadatafilter": "LicenseShortName|Artist|ObjectName"}
    return f"{API}?{urllib.parse.urlencode(params)}"


def _plain(html: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", html or ""))).strip()


def parse(data: dict) -> list[dict]:
    if data.get("error"):   # Commons answers HTTP 200 with an error body when busy: that is a failure, not "no pictures"
        raise RuntimeError(f"Commons: {data['error'].get('code', 'error')}")
    pages = sorted(data.get("query", {}).get("pages", []), key=lambda p: p.get("index", 0))
    out = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        if not info.get("thumburl"):
            continue
        out.append({"title": _plain(meta.get("ObjectName", {}).get("value")) or p["title"].removeprefix("File:"),
                    "thumb": info["thumburl"], "url": info["descriptionurl"],
                    "license": _plain(meta.get("LicenseShortName", {}).get("value")) or "see source",
                    "author": _plain(meta.get("Artist", {}).get("value")) or "unknown"})
    return out


def fetch(q: str, opener=None) -> list[dict]:
    return parse(_open(search_url(q), opener))


def wanted(recipe: dict) -> list[tuple[str, str]]:
    """(name, kind) worth a picture: every utensil, and ingredients that are not everyday ones."""
    names = [(u["name"], "utensil") for u in recipe.get("utensils", [])]
    names += [(i["name"], "ingredient") for i in recipe.get("ingredients", [])
              if i.get("category") not in CATEGORIES_SKIPPED]
    seen, out = set(), []
    for name, kind in names:
        key = name.strip().lower()
        if key and key not in COMMON and key not in seen:
            seen.add(key)
            out.append((name, kind))
    return out[:MAX_PREFETCH]


ADJECTIVES = {"brass", "steel", "stainless", "copper", "iron", "cast", "clay", "wooden", "big", "small", "large", "heavy",
              "traditional", "old", "indian", "fresh", "raw", "dry", "dried", "whole", "ground", "non-stick", "nonstick"}
HOW = re.compile(r"^(how (do (i|you)|to) \w+|what (is|are)|what does)\s+(an?|the)?\s*", re.I)   # "how to use a pressure cooker"
WIKI = "https://en.wikipedia.org/w/api.php"


def variants(q: str) -> list[str]:
    """The query, then simpler words (no adjectives like brass), then the app's own canonical name for it."""
    thing = HOW.sub("", q).strip() or q
    thing = PLAIN.get(thing.lower(), thing)
    plain = " ".join(w for w in thing.split() if w.lower() not in ADJECTIVES)
    out = [thing]
    for v in (plain, names.canonical(plain or q)):
        if v and v.lower() not in {x.lower() for x in out}:
            out.append(v)
    return out


def _open(url: str, opener=None) -> dict:
    """One GET. Wikimedia turns away quick repeated searches (429): wait a moment and ask once more."""
    request = urllib.request.Request(url, headers={"user-agent": USER_AGENT})
    for last in (False, True):
        try:
            with (opener or urllib.request.urlopen)(request, timeout=6) as response:
                return json.load(response)
        except urllib.error.HTTPError as e:
            if e.code != 429 or last:
                raise
            time.sleep(BUSY_WAIT_S)


def wiki_images(names_: list[str], opener=None) -> list[dict]:
    """The lead picture of the first Wikipedia page with exactly one of these names, if any. A name with several
    meanings ("Mace") has none."""
    params = {"action": "query", "format": "json", "formatversion": "2", "titles": "|".join(names_), "redirects": "1",
              "prop": "pageimages|pageprops", "ppprop": "disambiguation", "piprop": "thumbnail", "pithumbsize": str(THUMB_PX)}
    pages = _open(f"{WIKI}?{urllib.parse.urlencode(params)}", opener).get("query", {}).get("pages", [])
    return [{"title": p["title"], "thumb": p["thumbnail"]["source"],
             "url": f"https://en.wikipedia.org/wiki/{urllib.parse.quote(p['title'].replace(' ', '_'))}",
             "license": "see the Wikipedia page", "author": "Wikipedia contributors"}
            for p in pages if p.get("thumbnail") and "disambiguation" not in p.get("pageprops", {})][:1]


def find(q: str, kind: str = "utensil", opener=None) -> list[dict]:
    """The Wikipedia picture of the thing, then Commons' own shelf for this kind of thing with simpler and simpler words,
    down to the plain utensil ("tadka pan" -> "frying pan"). Raises if nothing was found and any request failed."""
    words = variants(q)
    last = words[-1].split()
    if kind == "utensil" and 1 < len(last) <= 3:
        words.append(PLAIN.get(last[-1].lower(), last[-1]))
    words = list(dict.fromkeys(words))
    found, errors = [], 0
    tries = [(wiki_images, words)] + [(fetch, f'{v} deepcat:"{SHELF[kind]}"') for v in words]
    for fn, what in tries:
        try:
            found += fn(what, opener)
        except Exception as e:
            errors += 1
            print(f"[references] {what}: {e}")
        if found and fn is fetch:
            break
    if errors and not found:   # some lookups failed and none found anything: say so, rather than claim there are no pictures
        raise RuntimeError("Wikimedia could not be reached")
    return found[:LIMIT]


def lookup(store, q: str, kind: str, opener=None) -> list[dict]:
    key = f"cache/refs/v2/{hashlib.sha256(f'{kind}:{q.strip().lower()}'.encode()).hexdigest()}.json"
    if store.head(key):
        return store.get_json(key)
    found = find(q.strip(), kind, opener)
    if found:   # never remember "nothing": it may only have been a busy moment
        store.put_json(key, found)
    return found


def prefetch(recipe: dict, store, opener=None) -> dict:
    """PREFETCH_REFERENCES=on: {lowercase name: [refs]} for the recipe's utensils and less-common ingredients.
    A failed lookup is left out (the Recipe page can still fetch it on tap)."""
    if os.environ.get("PREFETCH_REFERENCES", "off") != "on":
        return {}
    out = {}
    for name, kind in wanted(recipe):
        try:
            out[name.lower()] = lookup(store, name, kind, opener)
        except Exception as e:   # network or Commons error: skip this one, never fail the recipe
            print(f"[references] {name}: {e}")
    return out
