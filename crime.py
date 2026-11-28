"""Property crime near a point, from SF's public police incident reports (DataSF, no key).

Counts incidents within `radius_m` over the last 365 days, grouped into what a renter feels:
car break-ins, burglary, other theft, vandalism, robbery. Cached in crime/<lat>,<lon>.json.
"""
import json
import os
from datetime import date, timedelta

import requests

API = "https://data.sf.gov/resource/wg3w-h783.json"
CATEGORIES = ("Larceny Theft", "Burglary", "Malicious Mischief", "Motor Vehicle Theft", "Robbery")
CACHE = "crime"


def _group(category, subcategory):
    sub = (subcategory or "").lower()
    if "from vehicle" in sub:
        return "car_breakins"
    return {"Burglary": "burglary", "Malicious Mischief": "vandalism", "Robbery": "robbery",
            "Motor Vehicle Theft": "car_theft"}.get(category, "other_theft")


def nearby(lat, lon, radius_m=250):
    """Return {"total": n, "car_breakins": n, ...} for the last year around (lat, lon)."""
    key = f"{lat:.4f},{lon:.4f},{radius_m}"
    path = os.path.join(CACHE, key + ".json")
    if os.path.exists(path):
        return json.load(open(path))
    since = (date.today() - timedelta(days=365)).isoformat()
    cats = ",".join(f"'{c}'" for c in CATEGORIES)
    r = requests.get(API, timeout=30, params={
        "$select": "incident_category,incident_subcategory,count(*) as n",
        "$where": f"within_circle(point,{lat:.6f},{lon:.6f},{int(radius_m)}) "
                  f"AND incident_datetime > '{since}' AND incident_category in({cats})",
        "$group": "incident_category,incident_subcategory",
    })
    r.raise_for_status()
    out = {"total": 0}
    for row in r.json():
        g = _group(row["incident_category"], row.get("incident_subcategory"))
        out[g] = out.get(g, 0) + int(row["n"])
        out["total"] += int(row["n"])
    os.makedirs(CACHE, exist_ok=True)
    json.dump(out, open(path, "w"))
    return out


def level(total, cfg):
    """"low", "medium" or "high" against the thresholds in config.json."""
    if total >= cfg["high_at"]:
        return "high"
    return "medium" if total >= cfg["medium_at"] else "low"
