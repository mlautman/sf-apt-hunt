You are running my SF apartment search. Work in this repo on the main branch.

1. SCRAPE
   Run: python run_all.py
   It runs every source script in sources/, filters by price/beds/baths/neighborhood
   (config.json), skips anything in seen.json, downloads photos to photos/<id>/,
   and writes candidates.json and status.json.

2. FILL GAPS
   Read status.json. For any source that is "blocked", "error", or "zero_results",
   try opening its search URLs from config.json with your web fetch tool. If that
   works, treat qualifying listings (2+ bed, 1+ bath, <= $7,000, neighborhoods in
   config.json) as extra candidates: open each listing page and look at its photos.
   Skip any whose URL is already in seen.json.

3. READ FEEDBACK
   Read Mike's replies in the Slack DM since the last run. Add each reaction to the
   feedback log in taste.md, quoting him, newest first. Update the likes and dislikes.

4. EVALUATE PHOTOS
   Score every candidate with photos. Do not skip any on title or price.
   Use subagents, about 6 listings each, run in parallel. Each follows SCORING.md
   (which reads taste.md) and writes scores/<id>.json. Photos are opened one by one
   at full size, never as thumbnails or contact sheets.
   Furnished Finder listings are furnished and often mid-term; note that.

5. NOTIFY
   If at least one listing scores 7+, send ONE Slack DM to me (if Slack isn't
   connected, email me via Gmail) with, for each listing, best first (tier breaks ties:
   preferred > core > similar):
   neighborhood | $price | beds/baths | score/10
   two-sentence summary
   Pros / cons (one line each)
   Link
   Photo: photo_urls[hero_photo], as a bare URL on its own line so Slack shows it.
   If any source was blocked or broken this run, add one line at the end listing them.
   End with: "Reply with what you like and do not like."
   If nothing scores 7+, send nothing.

6. RECORD
   Run: python run_all.py --mark-seen <URLs of any extra listings from step 2>
   Commit seen.json and push to main. Do not commit photos/, candidates.json,
   status.json or scores/.
   Commit taste.md too.
