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

3. EVALUATE PHOTOS
   For each candidate, view the images in photo_files (or on the listing page if
   photo_count < 3). Skip listings with fewer than 2 real interior photos, or only
   renders, stock, or exterior shots. Score 1-10 on:
   - Light: natural light, window size and exposure
   - Condition: updated vs. dated finishes, wear, cleanliness
   - Character: hardwood floors, period details, layout flow, ceiling height
   - Kitchen and bathroom quality
   - Red flags (deduct): wall-to-wall carpet, drop ceilings, dark or basement-level
     feel, awkward layout, heavily edited or fisheye photos
   Overall score = your holistic judgment, not an average. Write a 2-sentence
   description of the look and feel. Use tier as a tiebreaker:
   preferred > core > similar. Furnished Finder listings are furnished and often
   mid-term; note that.

4. NOTIFY
   If at least one listing scores 7+, send ONE Slack DM to me (if Slack isn't
   connected, email me via Gmail) with, for each listing, best first:
   neighborhood | $price | beds/baths | score/10
   2-sentence look-and-feel description
   Pros / cons (one line each)
   Link
   If any source was blocked or broken this run, add one line at the end listing them.
   If nothing scores 7+, send nothing.

5. RECORD
   Run: python run_all.py --mark-seen <URLs of any extra listings from step 2>
   Commit seen.json and push to main. Do not commit photos/, candidates.json,
   or status.json.
