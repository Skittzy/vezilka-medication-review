"""Resolve extracted ingredient names within the versioned demo formulary."""
import csv
import unicodedata
from functools import lru_cache
from pathlib import Path

from .NormalizeDrug import normalize

DRUGS = Path(__file__).resolve().parents[1] / "data/interactions/drugs.csv"

# Spellings in the synthetic charts, including the registered Eplerenone Sandoz
# product and the chart's repeated misspelling. No approximate local matching.
ALIASES = {
    "еплеренон": "eplerenone", "еплереон": "eplerenone",
    "eplerenon": "eplerenone", "eplerenonot": "eplerenone",
    "еплеренон сандоз": "eplerenone", "eplerenone sandoz": "eplerenone",
    "кларитромицин": "clarithromycin", "klaritromicin": "clarithromycin",
}


@lru_cache(maxsize=1)
def formulary():
    with DRUGS.open(encoding="utf-8-sig", newline="") as stream:
        return {row["name"]: row["rxcui"] for row in csv.DictReader(stream)}


def resolve(name):
    key = " ".join(name.casefold().split())
    key = ALIASES.get(key, key)
    drugs = formulary()
    if key in drugs:
        return {"status": "resolved", "rxcui": drugs[key]}
    scripts = {unicodedata.name(c, "").split(" ")[0] for c in key if c.isalpha()}
    if {"LATIN", "CYRILLIC"} <= scripts:
        return {"status": "ambiguous", "rxcui": None}
    # Only send a single medicine-like token to the public terminology service.
    if len(key) > 80 or not key.replace("-", "").isalpha():
        return {"status": "ambiguous", "rxcui": None}
    result = normalize(key)
    if result.get("reason") == "unrecognized":
        return {"status": "unsupported", "rxcui": None}
    if result["status"] != "exact" or len(result["ingredients"]) != 1:
        return {"status": "ambiguous", "rxcui": None}
    rxcui = drugs.get(result["ingredients"][0])
    return {"status": "resolved" if rxcui else "unsupported", "rxcui": rxcui}
