"""Build site/ for the review page from candidates.json and scores/.

  python build_page.py [min_score]   # default 6; writes site/index.html, site/listings.json, site/p/...
"""
import glob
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
rows = rows[:MAX_LISTINGS]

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
    where = (c["location_text"].split("|")[0].strip() or "San Francisco").title()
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
