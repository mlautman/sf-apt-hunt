"""Cheap checks before photo scoring, and small photo copies for the scorer.

  python prefilter.py

For each candidate in candidates.json it fetches the location facts (crime, drive,
transit). A listing that cannot reach notify.min_score even with a perfect photo
score is marked skip and logged to history.jsonl. The rest get photos shrunk to
score_photos/<id>/ (the page keeps the full-size ones) and to_score = true.
"""
import json
import os
from datetime import date

from PIL import Image

from location import context, final_score

SCORE_PX = 800

cfg = json.load(open("config.json"))
cands = json.load(open("candidates.json"))
need = cfg["notify"]["min_score"]
kept = skipped = 0
with open("history.jsonl", "a") as log:
    for c in cands:
        if not c.get("photo_files"):
            c["to_score"] = False
            continue
        if os.path.exists(os.path.join("scores", c["id"] + ".json")):
            c["to_score"] = False  # scored on an earlier run; build_page.py reuses it
            continue
        ctx = context(c, cfg, photos=False)
        best = final_score(10, ctx["adjust"])
        if best < need:
            c["to_score"] = False
            skipped += 1
            log.write(json.dumps({"date": date.today().isoformat(), "url": c["url"], "id": c["id"],
                                  "result": "skipped", "best_possible": best,
                                  "crime": (ctx["crime"] or {}).get("level"),
                                  "drive_min": ctx["car"].get("minutes")}) + "\n")
            continue
        small = []
        os.makedirs(os.path.join("score_photos", c["id"]), exist_ok=True)
        for f in c["photo_files"]:
            dst = os.path.join("score_photos", c["id"], os.path.basename(f))
            im = Image.open(f).convert("RGB")
            im.thumbnail((SCORE_PX, SCORE_PX))
            im.save(dst, quality=80)
            small.append(dst)
        c["score_photo_files"] = small
        c["to_score"] = True
        kept += 1
json.dump(cands, open("candidates.json", "w"), indent=1)
print(f"to score: {kept}, skipped (cannot reach {need}): {skipped}")
