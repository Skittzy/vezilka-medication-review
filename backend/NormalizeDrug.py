"""Map a medication name to its active ingredient(s) using the RxNorm API.

Requires: pip install requests
"""
import time
from functools import lru_cache

import requests

BASE = "https://rxnav.nlm.nih.gov/REST"


def get(path, **params):
    time.sleep(0.1)  # stay well under 20 requests per second
    response = requests.get(f"{BASE}/{path}", params=params, timeout=10)
    response.raise_for_status()
    return response.json()


@lru_cache(maxsize=10000)
def ingredients(rxcui):
    data = get(f"rxcui/{rxcui}/related.json", tty="IN")
    groups = data.get("relatedGroup", {}).get("conceptGroup", [])
    return tuple(sorted(
        concept["name"].lower()
        for group in groups
        for concept in group.get("conceptProperties", [])
    ))


def exact_match(name):
    data = get("rxcui.json", name=name, search=2)  # exact or normalized
    return data.get("idGroup", {}).get("rxnormId", [])


def approximate_match(name):
    data = get("approximateTerm.json", term=name, maxEntries=5)
    candidates = data.get("approximateGroup", {}).get("candidate", [])
    return [c["rxcui"] for c in candidates if c.get("rank") == "1"]


@lru_cache(maxsize=10000)
def normalize(name):
    for method, search in (("exact", exact_match), ("fuzzy_check", approximate_match)):
        found = {ingredients(rxcui) for rxcui in search(name)}
        found.discard(())
        if len(found) == 1:
            return {"input": name, "ingredients": list(found.pop()), "status": method}
        if found:
            return {"input": name, "ingredients": [], "status": "needs_review", "reason": "ambiguous"}
    return {"input": name, "ingredients": [], "status": "needs_review", "reason": "unrecognized"}


#
#
# if __name__ == "__main__":
#     for drug in ["Lipitor", "acetaminophen", "metfromin", "Augmentin", "xyzabc"]:
#         print(normalize(drug))
