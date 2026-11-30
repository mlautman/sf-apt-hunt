You are running Mike's SF apartment search. Work in this repo on main.
Never print GOOGLE_MAPS_API_KEY or any token.

How to run commands: run every step in the FOREGROUND with the Bash tool's timeout set
to 600000 ms. Never use run_in_background, Monitor or sleep loops. Your run ends the
moment you end your turn, so do not stop until step 8 is pushed. Use `python3` and
`python3 -m pip`, never bare `python` or `pip` (they are different Pythons here).

Rule: message Mike ONLY when this run finds a NEW listing scoring at or above
`notify.min_score` in config.json. A run with nothing new and good sends nothing.

1. SETUP
   python3 -m pip install -q --ignore-installed -r requirements.txt

2. FEEDBACK
   Read Mike's Slack DM replies since the last run, and his votes if you can read the
   review page's `votes` collection (ArtifactData, url in config.json `page.url`).
   Add each new reaction to taste.md as taste.md says: firm rules only from his own
   words, leanings with a round count, quotes newest first. If there is none, skip.

3. SCRAPE
   python3 run_all.py
   It skips listings in seen.json, drops shared-laundry listings, downloads photos and
   writes candidates.json and status.json. If candidates.json is empty, still run step 6 (it checks which old listings are gone), then 7a and 8.

4. PRE-CHECK (free, before any photo is looked at)
   python3 prefilter.py
   It adds crime and commute and marks to_score = false for listings that cannot
   reach notify.min_score even with a perfect photo score. If nothing has
   to_score = true, still run step 6 (it checks which old listings are gone), then 7a and 8.

5. SCORE
   Score only candidates with to_score = true. Use subagents with model "opus",
   about 6 listings each, in parallel. Each follows SCORING.md (which reads taste.md)
   and writes scores/<id>.json. Do not score any listing yourself.

6. BUILD
   python3 build_page.py 1
   It merges new listings into db/listings.json, drops old ones no longer on the
   market, and adds all photos, the full description, crime nearby (DataSF) and the drive and
   transit time to work, and writes site/listings.json. The `overall` in that file is
   the final score (photo score, then crime and commute adjustments).

7. PUBLISH AND NOTIFY
   a. PAGE: if site/changed.txt says yes, publish to the page in config.json `page.url`:
      site/index.html as the page, plus files listings.json and every path listed in
      site/new_files.txt (one photo bundle per new listing, p/<id>.json; older bundles are already on the page).
      Do this even when no message is sent.
   b. MESSAGE: from site/listings.json take listings with new = true and
      overall >= notify.min_score. If there are none, send nothing.
      Otherwise send ONE Slack DM to Mike (Gmail if Slack is not connected). Best first:
      neighborhood | $price | beds/baths | score/10 | drive N min, transit N min
      one-sentence summary
      listing link
      End with the page link, and one line naming any source blocked this run.

8. RECORD
   python3 run_all.py --mark-seen
   Commit seen.json, history.jsonl, db/listings.json and taste.md, then push to main. Do not commit photos/, enrich/,
   crime/, commute/, scores/, score_photos/, site/, candidates.json or status.json.
   If the push to main is refused, push to a branch named state/<UTC date-time>
   and say so in the next message you send (do not send a message just for this).
