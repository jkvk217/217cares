"""Tag the pantries whose notes state a visit limit, so the app can warn people."""

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "data", "pantries.json")

LIMITS = {
    "kumler-outreach": 30,          # once per month per household
    "washington-street-mission": 30,  # once per month
    "abundant-faith": 30,           # once per 30 days
    "grace-lutheran": 30,           # once per 30 days
    "st-martin-de-porres": 7,       # once per week
}

with open(PATH, encoding="utf-8") as handle:
    data = json.load(handle)

for pantry in data["pantries"]:
    if pantry["id"] in LIMITS:
        pantry["limitDays"] = LIMITS[pantry["id"]]

with open(PATH, "w", encoding="utf-8") as handle:
    json.dump(data, handle, indent=2, ensure_ascii=False)
    handle.write("\n")

print("tagged:", ", ".join(sorted(LIMITS)))
