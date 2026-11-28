"""Run every enabled source, filter, dedup, fetch details + photos.

  python run_all.py                       # scrape -> candidates.json, status.json, photos/
  python run_all.py --mark-seen [URL...]  # after evaluation: mark candidates (+ extra URLs) as seen
"""
import hashlib
import importlib
import json
import os
import re
import sys
from datetime import date, timedelta

import enrich
from sources.common import Blocked, canonical_url, detail_info, download, fetch

CONFIG, SEEN, CANDS, STATUS, PHOTOS = "config.json", "seen.json", "candidates.json", "status.json", "photos"
SEEN_TTL_DAYS = 60


def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f, indent=2)


def addr_key(l):
    a = re.sub(r"[^a-z0-9]", "", (l.get("address") or "").lower())
    return f"addr:{a}:{l.get('price')}" if len(a) > 6 else None


def keys_for(l):
    ks = [canonical_url(l["url"])]
    if addr_key(l):
        ks.append(addr_key(l))
    return ks


IN_UNIT = re.compile(r"w/d in unit|washer.{0,15}dryer in unit|in[- ]unit (laundry|washer|w/d)|"
                     r"washers? and dryers? in (the )?(unit|apartment|flat|home)|laundry:? in[- ]unit|in-unit")
SHARED = re.compile(r"laundry (in bldg|on site|in building)|on[- ]site laundry|shared laundry|coin[- ]op|laundry room|no laundry on site")


def laundry(text):
    """Return "in_unit", "shared" or "unknown" from the listing text."""
    t = text.lower()
    if IN_UNIT.search(t):
        return "in_unit"
    return "shared" if SHARED.search(t) else "unknown"


def tier(text, cfg):
    t = text.lower()
    for name in ("preferred", "core", "similar"):
        if any(re.search(r"\b" + re.escape(k) + r"\b", t) for k in cfg["neighborhoods"][name]):
            return name
    zips = re.findall(r"\b(94\d{3})\b", t)
    for z in zips:
        if z in cfg["zips"]:
            return cfg["zips"][z]
    return "excluded" if zips else "unknown"


def mark_seen(extra_urls):
    seen = load(SEEN, {})
    today = date.today().isoformat()
    for c in load(CANDS, []):
        for k in keys_for(c):
            seen[k] = today
    for u in extra_urls:
        seen[canonical_url(u)] = today
    save(SEEN, seen)
    print(f"seen.json now has {len(seen)} entries")


def main():
    cfg = load(CONFIG, None)
    f = cfg["filters"]
    seen = load(SEEN, {})
    cutoff = (date.today() - timedelta(days=SEEN_TTL_DAYS)).isoformat()
    seen = {k: v for k, v in seen.items() if v >= cutoff}
    today = date.today().isoformat()

    status, pool, batch_keys = {}, [], set()
    for name, sc in cfg["sources"].items():
        if not sc.get("enabled"):
            continue
        if not sc.get("urls"):
            status[name] = {"state": "no_urls_configured"}
            continue
        mod = importlib.import_module(f"sources.{name}")
        found, errors = 0, []
        for url in sc["urls"]:
            try:
                res = [l.to_dict() for l in mod.search(url)]
                found += len(res)
                pool += res
            except Blocked as e:
                errors.append(f"blocked: {e}")
            except Exception as e:  # keep going; report it
                errors.append(f"{type(e).__name__}: {e}")
        state = "ok" if found else ("blocked" if any(x.startswith("blocked") for x in errors)
                                    else "error" if errors else "zero_results")
        status[name] = {"state": state, "found": found, "errors": errors}

    # basic filters + dedup
    stage = []
    for l in pool:
        ks = keys_for(l)
        if any(k in seen or k in batch_keys for k in ks):
            continue
        if l["price"] and l["price"] > f["max_price"]:
            continue
        if l["beds"] is not None and l["beds"] < f["min_beds"]:
            continue
        if l["baths"] is not None and l["baths"] < f["min_baths"]:
            continue
        l["tier"] = tier(" ".join([l["title"], l["address"], l["location_text"]]), cfg)
        if l["tier"] == "excluded":
            continue
        batch_keys.update(ks)
        stage.append(l)

    order = {"preferred": 0, "core": 1, "similar": 2, "unknown": 3}
    stage.sort(key=lambda l: (order[l["tier"]], l["price"] or 99999))

    candidates = []
    os.makedirs(PHOTOS, exist_ok=True)
    for l in stage[: f["max_detail_fetches"]]:
        extra = {}
        try:
            html = fetch(l["url"])
            photos, loc_text, beds, baths, details = detail_info(html, l["url"])
            extra = enrich.parse(html, l["url"], l["source"])
        except Exception as e:
            photos, loc_text, beds, baths, details = [], "", None, None, ""
            l["detail_error"] = str(e)[:200]
        rich = "\n".join(extra.get("tags", []) + [extra.get("description", "")]).strip()
        if len(rich) > len(details):
            details = rich
        l["beds"] = l["beds"] if l["beds"] is not None else beds
        l["baths"] = l["baths"] if l["baths"] is not None else baths
        l["location_text"] = (l["location_text"] + " | " + loc_text).strip(" |")
        if l["tier"] == "unknown":
            l["tier"] = tier(l["location_text"], cfg)
        bad_bb = (l["beds"] is not None and l["beds"] < f["min_beds"]) or \
                 (l["baths"] is not None and l["baths"] < f["min_baths"])
        l["laundry_text"] = laundry(" ".join([details, l["title"], l["location_text"]]))
        no_wd = f.get("require_in_unit_laundry") and l["laundry_text"] == "shared"
        if no_wd or l["tier"] == "excluded" or bad_bb or (l["tier"] == "unknown" and not f["keep_unknown_location"]):
            for k in keys_for(l):  # don't re-fetch next run
                seen[k] = today
            continue

        pid = hashlib.sha1(canonical_url(l["url"]).encode()).hexdigest()[:10]
        cache = os.path.join(enrich.CACHE, pid + ".json")
        if extra and not os.path.exists(cache):  # enrich() reads this instead of fetching again
            os.makedirs(enrich.CACHE, exist_ok=True)
            save(cache, extra)
        pdir = os.path.join(PHOTOS, pid)
        os.makedirs(pdir, exist_ok=True)
        urls = list(dict.fromkeys(extra.get("photo_urls", []) + photos + l["photos"]))
        saved, saved_urls = [], []
        for i, u in enumerate(urls):
            if len(saved) >= f["photos_per_listing"]:
                break
            p = os.path.join(pdir, f"{i:02d}.jpg")
            if download(u, p):
                saved.append(p)
                saved_urls.append(u)
        l.update(id=pid, details=details, photo_files=saved, photo_urls=saved_urls, photo_count=len(saved), photos=urls[:12])
        candidates.append(l)

    save(SEEN, seen)
    save(CANDS, candidates)
    save(STATUS, status)
    print(json.dumps({"sources": status, "raw_listings": len(pool),
                      "after_filters": len(stage), "candidates": len(candidates)}, indent=2))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--mark-seen":
        mark_seen(sys.argv[2:])
    else:
        main()
