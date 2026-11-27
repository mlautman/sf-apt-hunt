# SF apartment hunter

One script per source in `sources/`, orchestrated by `run_all.py`. Claude
(as a scheduled routine) runs the scripts, judges the photos, and messages you.

## Setup (about 10 minutes)

1. **Create a private GitHub repo** and push this folder to it.

2. **Add search URLs** to `config.json`. For each site: open it in a browser,
   search San Francisco rentals, set filters (2+ bd, 1+ ba, max $7,000, and
   neighborhoods if the site supports drawing/selecting them), then copy the
   URL from the address bar into that source's `"urls"` list. You can add
   several URLs per source (e.g. one per neighborhood). Craigslist is
   prefilled. Leave a source's list empty to skip it.

3. **Test locally (optional):**
   `pip install -r requirements.txt`
   `python -m sources.zillow` (tests one source)
   `python run_all.py` (full run)

4. **Create the routine** at claude.ai/code/routines -> New:
   - Prompt: paste `ROUTINE_PROMPT.md`
   - Repository: your repo
   - Cloud environment -> edit it:
     - Network access: **Full** (or Custom with these sites' domains plus
       their image hosts). The default "Trusted" setting blocks rental sites.
     - Setup script: `pip install -r requirements.txt`
   - Connectors: keep Slack and/or Gmail, remove the rest
   - Trigger: Schedule. For every 2 hours, pick Custom and use
     `0 */2 * * *` (cron hours are UTC).

5. Click **Run now** once and read the session transcript to see which
   sources worked.

## Adding a source
Copy `sources/hotpads.py` to `sources/<name>.py`, change `SOURCE`, and add a
`"<name>"` entry in `config.json`. The generic parser reads JSON-LD and
embedded page JSON, which most listing sites include.

## Tuning
- Neighborhood keywords, zip tiers, price, photo count: `config.json`
- Photo rubric and notification threshold: `ROUTINE_PROMPT.md`
- `seen.json` auto-expires entries after 60 days.
