"""Build site/ for the review page from candidates.json and scores/.

  python build_page.py [min_score]   # default 6; writes site/index.html, site/listings.json, site/p/...
"""
import base64
import glob
import io
import re
from urllib.parse import quote_plus
import json
import os
import shutil
import sys
from datetime import date, datetime, timedelta, timezone

from PIL import Image

from available import still_listed
from dedup import fold
from location import context, final_score
from enrich import enrich

MIN = int(sys.argv[1]) if len(sys.argv) > 1 else 6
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
rows = picked

shutil.rmtree("site", ignore_errors=True)
os.makedirs("site/p")
shutil.copy("page/index.html", "site/index.html")
run = date.today().isoformat()
run_id = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
DB = "db/listings.json"
def q_addr(c, e):
    return (e.get("map_address") or c.get("address") or neighborhood(c)) + ", San Francisco, CA"


def next_weekday():
    d = date.today() + timedelta(days=1)
    while d.weekday() > 4:
        d += timedelta(days=1)
    return d.strftime("%m/%d/%Y")


out = []
for s, c in rows:
    e = enrich(c)
    files = e.get("photo_files") or c["photo_files"]
    photos = []
    for k, f in enumerate(files):
        dst = f"p/{c['id']}_{k:02d}.jpg"
        im = Image.open(f).convert("RGB")
        im.thumbnail((1400, 1400))
        im.save("site/" + dst, quality=76)
        photos.append(dst)
    if e.get("lat"):
        maps = f"https://www.google.com/maps/search/?api=1&query={e['lat']},{e['lon']}"
    else:
        q = q_addr(c, e)
        maps = "https://www.google.com/maps/search/?api=1&query=" + quote_plus(q)
    origin = f"{e['lat']},{e['lon']}" if e.get("lat") else q_addr(c, e)
    commute = ("https://www.google.com/maps?saddr=" + quote_plus(origin) + "&daddr=" + quote_plus(cfg["commute"]["destination"])
               + "&dirflg=r&ttype=arr&date=" + next_weekday() + "&time=" + quote_plus(cfg["commute"]["arrive_by"]))
    ctx = context(c, cfg)
    crime, trip, car = ctx["crime"], ctx["trip"], ctx["car"]
    sqft = re.search(r"(\d{3,4})\s*ft", " ".join(e.get("tags", [])) + " " + c.get("location_text", ""))
    out.append({
        "id": c["id"], "url": c["url"], "source": c["source"].replace("_", ".").capitalize(), "run": run,
        "where": neighborhood(c), "tier": c["tier"], "price": c["price"], "beds": c["beds"], "baths": c["baths"],
        "sqft": int(sqft.group(1)) if sqft else None, "title": c.get("title", ""),
        "address": e.get("map_address") or c.get("address") or "", "maps": maps, "lat": e.get("lat"), "lon": e.get("lon"), "commute": commute, "commute_to": cfg["commute"]["destination"], "arrive_by": cfg["commute"]["arrive_by"], "posted": e.get("posted"),
        "overall": final_score(s["overall"], ctx["adjust"]), "trip": trip, "drive": car, "photo_score": s["overall"], "crime": crime,
        "crime_radius_m": cfg["crime"]["radius_m"], "summary": s["summary"], "pros": s["pros"], "cons": s["cons"],
        "scores": {k: s.get(k) for k in ("light", "condition", "character", "kitchen", "bath")},
        "red_flags": s.get("red_flags", []),
        "washer_dryer": s.get("washer_dryer"), "parking": s.get("parking"), "outdoor": s.get("outdoor"),
        "staged": s.get("staged"), "furniture_in_photos": s.get("furniture_in_photos"),
        "email": (re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", e.get("description") or c.get("details", "")) or [None])[0], "furnished": bool(c.get("furnished")), "outside": bool(s.get("outside")),
        "description": e.get("description") or c.get("details", ""), "tags": e.get("tags", []),
        "photos": photos,
    })
out.sort(key=lambda o: -o["overall"])
seen_maps, dedup = set(), []
for o in out:
    if o["maps"] in seen_maps:
        continue
    seen_maps.add(o["maps"])
    dedup.append(o)
out = dedup
with open("history.jsonl", "a") as log:
    for o in out:
        log.write(json.dumps({"date": run, "url": o["url"], "id": o["id"], "result": "scored",
                              "overall": o["overall"], "photo_score": o["photo_score"], "where": o["where"],
                              "price": o["price"], "crime": (o["crime"] or {}).get("level"),
                              "drive_min": o["drive"].get("minutes"), "transit_min": o["trip"].get("minutes")}) + "\n")
# Merge into the stored list: new listings join, old ones stay while still on the market.
os.makedirs("db", exist_ok=True)
store = json.load(open(DB)) if os.path.exists(DB) else {}
new_ids = []
for o in out:
    if o["id"] not in store:
        o["first_seen"] = run_id
        new_ids.append(o["id"])
    else:
        o["first_seen"] = store[o["id"]].get("first_seen", run_id)
    store[o["id"]] = o
gone = []
for lid, o in list(store.items()):
    if lid in new_ids:
        continue
    if not still_listed(o["url"]):
        gone.append(lid)
        del store[lid]
folded = fold(store, new_ids)
json.dump(store, open(DB, "w"), indent=1)

# One photo bundle per listing (p/<id>.json, a list of data URIs): the page has a file limit.
ALL_PACKS = "--all-packs" in sys.argv
packs = []
for o in store.values():
    if o.get("pack") and not ALL_PACKS and o["id"] not in new_ids:
        continue
    cache = os.path.join("enrich", o["id"] + ".json")
    files = json.load(open(cache)).get("photo_files", []) if os.path.exists(cache) else []
    files = [f for f in files if os.path.exists(f)] or [f for f in (o.get("photos") or []) if os.path.exists(os.path.join("site", f))]
    files = [f if os.path.exists(f) else os.path.join("site", f) for f in files]
    if not files and os.path.isdir(os.path.join("artifact_photos", o["id"])):
        files = sorted(glob.glob(os.path.join("artifact_photos", o["id"], "*.jpg")))
    if not files:
        print("no photos for", o["id"])
        continue
    uris = []
    for f in files:
        im = Image.open(f).convert("RGB")
        im.thumbnail((1200, 1200))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=75)
        uris.append("data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode())
    o["pack"] = "p/" + o["id"] + ".json"
    o["photo_count"] = len(uris)
    o["photos"] = []
    json.dump(uris, open(os.path.join("site", o["pack"]), "w"))
    packs.append(o["pack"])
json.dump(store, open(DB, "w"), indent=1)

listings = sorted(store.values(), key=lambda o: -o["overall"])
for o in listings:
    o["new"] = o["id"] in new_ids
json.dump({"run": run, "run_id": run_id, "listings": listings}, open("site/listings.json", "w"), indent=1)
new_files = packs
open("site/new_files.txt", "w").write("\n".join(new_files))
changed = bool(new_ids or gone or packs)
open("site/changed.txt", "w").write("yes" if changed else "no")
print(f"{len(new_ids)} new, {len(listings) - len(new_ids)} still listed, {len(gone)} gone, {len(folded)} duplicates folded; "
      f"{len(new_files)} new photo bundles; page changed: {changed}")
