"""Build site/ for the review page from candidates.json and scores/.

  python build_page.py [min_score]   # default 6; writes site/index.html, site/listings.json, site/p/...
"""
import glob
import re
import json
import os
import shutil
import sys
from datetime import date

from PIL import Image

MIN = int(sys.argv[1]) if len(sys.argv) > 1 else 6
MAX_LISTINGS = 15
TIER = {"preferred": 0, "core": 1, "similar": 2}

cands = {c["id"]: c for c in json.load(open("candidates.json")) if c.get("id")}
rows = []
for f in glob.glob("scores/*.json"):
    s = json.load(open(f))
    c = cands.get(s["id"])
    if c and s["overall"] >= MIN:
        rows.append((s, c))
rows.sort(key=lambda r: (-r[0]["overall"], TIER.get(r[1]["tier"], 3), r[1]["price"] or 99999))

ADDR = re.compile(r"\b(\d{2,5})\s+([a-z]+)\s+(?:st|street|ave|avenue|blvd|way|ter|terrace)\b")
cfg = json.load(open("config.json"))
HOODS = [h for t in ("preferred", "core", "similar") for h in cfg["neighborhoods"][t]]


def text_of(c):
    return " ".join([c.get("address", ""), c.get("title", ""), c.get("location_text", ""), c.get("details", "")[:400]]).lower()


def addr_key(c):
    m = ADDR.search(text_of(c))
    return f"{m.group(1)} {m.group(2)}" if m else None


def neighborhood(c):
    t = text_of(c)
    found = [h for h in HOODS if re.search(r"\b" + re.escape(h) + r"\b", t)]
    return max(found, key=len).title() if found else "San Francisco"


picked, keys = [], set()
for s, c in rows:
    k = addr_key(c)
    if k and k in keys:
        continue
    keys.add(k)
    picked.append((s, c))
main = [r for r in picked if not r[0].get("outside")][:MAX_LISTINGS]
outside = [r for r in picked if r[0].get("outside")][:2]
rows = main + outside

shutil.rmtree("site", ignore_errors=True)
os.makedirs("site/p")
shutil.copy("page/index.html", "site/index.html")
run = date.today().isoformat()
out = []
for s, c in rows:
    hero = s.get("hero_photo", 0)
    files = c["photo_files"]
    order = [hero] + [i for i in range(len(files)) if i != hero]
    photos = []
    for k, i in enumerate(order):
        dst = f"p/{c['id']}_{k}.jpg"
        im = Image.open(files[i]).convert("RGB")
        im.thumbnail((1100, 1100))
        im.save("site/" + dst, quality=78)
        photos.append(dst)
    where = neighborhood(c)
    out.append({
        "id": c["id"], "url": c["url"], "source": c["source"].capitalize(), "run": run,
        "where": where, "price": c["price"], "beds": c["beds"], "baths": c["baths"],
        "overall": s["overall"], "summary": s["summary"], "pros": s["pros"], "cons": s["cons"],
        "washer_dryer": s.get("washer_dryer"), "parking": s.get("parking"), "outdoor": s.get("outdoor"),
        "staged": s.get("staged"), "furnished": bool(c.get("furnished")), "outside": bool(s.get("outside")),
        "photos": photos,
    })
json.dump({"run": run, "listings": out}, open("site/listings.json", "w"), indent=1)
print(len(out), "listings,", sum(len(o["photos"]) for o in out), "photos")
