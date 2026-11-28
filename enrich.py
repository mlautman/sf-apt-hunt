"""Collect everything the review page shows for one listing: all photos, full text, map point.

Results are cached in enrich/<id>.json and enrich/<id>/NN.jpg, so a listing is fetched once.
"""
import json
import os
import re
import sys
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from sources.common import detail_info, download, embedded_json, fetch, walk

CACHE = "enrich"
CL_IMG = re.compile(r"images\.craigslist\.org/([A-Za-z0-9]+_[A-Za-z0-9]+_[A-Za-z0-9]+)_\d+x\d+[a-z]?\.jpg")


def _craigslist(soup, html):
    out = {}
    m = soup.select_one("#map")
    if m and m.get("data-latitude"):
        out["lat"], out["lon"] = float(m["data-latitude"]), float(m["data-longitude"])
    a = soup.select_one(".mapaddress")
    if a:
        out["map_address"] = a.get_text(" ", strip=True)
    body = soup.select_one("#postingbody")
    if body:
        for junk in body.select(".print-information, .print-qrcode-container"):
            junk.decompose()
        out["description"] = body.get_text("\n", strip=True).replace("QR Code Link to This Post", "").strip()
    out["tags"] = [s.get_text(" ", strip=True) for s in soup.select(".attrgroup span, .attrgroup .attr")
                   if s.get_text(strip=True)]
    t = soup.select_one("time.date.timeago, .postinginfos time")
    if t and t.get("datetime"):
        out["posted"] = t["datetime"][:10]
    ids = list(dict.fromkeys(CL_IMG.findall(html)))
    out["photo_urls"] = [f"https://images.craigslist.org/{i}_1200x900.jpg" for i in ids]
    return out


def _generic(html, url):
    photos, _, _, _, details = detail_info(html, url)
    out = {"photo_urls": photos, "description": details}
    _, blobs = embedded_json(html)
    for blob in blobs:
        for d in walk(blob):
            lat, lon = d.get("latitude"), d.get("longitude")
            if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
                out["lat"], out["lon"] = float(lat), float(lon)
                return out
    return out


def _next_data(html):
    s = BeautifulSoup(html, "html.parser").find("script", id="__NEXT_DATA__")
    return json.loads(s.string)


def _bb_tag(beds, baths):
    if beds is None:
        return None
    return f"{beds:g}BR / {baths:g}Ba" if baths is not None else f"{beds:g}BR"


def _trulia_lines(cat, out):
    for a in cat.get("attributes") or []:
        name, value = a.get("formattedName"), a.get("formattedValue")
        if value:
            out.append(f"{name}: {value}" if name else value)
    for n in cat.get("additionalNotes") or []:
        text = n if isinstance(n, str) else (n or {}).get("formattedValue") or (n or {}).get("value")
        if text:
            out.append(text)
    for sub in cat.get("categories") or []:
        _trulia_lines(sub, out)


def _trulia(html):
    hd = _next_data(html)["props"]["homeDetails"]
    out = {}
    loc = hd.get("location") or {}
    c = loc.get("coordinates") or {}
    if c.get("latitude") is not None:
        out["lat"], out["lon"] = float(c["latitude"]), float(c["longitude"])
    out["map_address"] = loc.get("homeFormattedAddress") or ""
    feats = hd.get("features") or {}
    facts, tags = [], []
    for h in feats.get("highlightedInfoAttributes") or []:
        a = h.get("attribute") or {}
        name, value = a.get("formattedName"), a.get("formattedValue")
        if not value or value == "See Home Details":
            continue
        facts.append(f"{name}: {value}")
        if name in ("Parking", "Laundry"):
            tags.append(value.lower())
    _trulia_lines(feats, facts)
    text = ((hd.get("description") or {}).get("value") or "").strip()
    out["description"] = "\n".join([text, ""] + list(dict.fromkeys(facts))).strip()
    beds = (hd.get("bedrooms") or {}).get("value")
    baths = (hd.get("bathrooms") or {}).get("value")
    sqft = re.sub(r"[^\d]", "", (hd.get("floorSpace") or {}).get("formattedDimension") or "")
    tags = [_bb_tag(beds, baths), f"{sqft} ft2" if sqft else None] + tags
    tags += [t["formattedName"].lower() for t in hd.get("heroTags") or [] if t.get("level") == "NORMAL"]
    out["tags"] = [t for t in tags if t]
    listed = ((hd.get("activeListing") or {}).get("dateListed") or "")[:10]
    if listed:
        out["posted"] = listed
    photos = [(p.get("url") or {}) for p in (hd.get("media") or {}).get("photos") or []]
    out["photo_urls"] = [u.get("hiDpiLargeSrc") or u.get("largeSrc") for u in photos
                         if u.get("hiDpiLargeSrc") or u.get("largeSrc")]
    return out


def _zillow(html):
    """Zillow building pages (/apartments/...). Other Zillow pages use the generic parser."""
    b = _next_data(html)["props"]["pageProps"]["componentProps"]["initialReduxState"]["gdp"]["building"]
    out = {}
    if b.get("latitude") is not None:
        out["lat"], out["lon"] = float(b["latitude"]), float(b["longitude"])
    out["map_address"] = b.get("fullAddress") or ", ".join(
        str(b[k]) for k in ("streetAddress", "city", "zipcode") if b.get(k))
    facts = []
    summary = b.get("amenitySummary") or {}
    if summary.get("laundry"):
        facts.append("Laundry: " + ", ".join(summary["laundry"]))
    sa = b.get("structuredAmenities") or {}
    for section in ("unitFeatures", "buildingAmenities", "policies"):
        for g in (sa.get(section) or {}).get("amenityGroups") or []:
            title = g.get("title") or ""
            for a in g.get("amenities") or []:
                facts.append(a if title in ("", "Other") else f"{title}: {a}")
    facts += sa.get("specialFeatures") or []
    out["description"] = "\n".join([(b.get("description") or "").strip(), ""] + list(dict.fromkeys(facts))).strip()
    tags = list(summary.get("buildingDetails") or [])
    for g in (sa.get("policies") or {}).get("amenityGroups") or []:
        if g.get("title") == "Parking":
            tags += [f"parking: {a.lower()}" for a in g.get("amenities") or []]
    out["tags"] = tags
    out["photo_urls"] = [f"https://photos.zillowstatic.com/fp/{p['photoKey']}-uncropped_scaled_within_1536_1152.jpg"
                         for p in b.get("photos") or [] if p.get("photoKey")]
    return out


def _rent_com(html):
    L = _next_data(html)["props"]["pageProps"]["pageData"]["listing"]
    out = {}
    loc = L.get("location") or {}
    if loc.get("lat") is not None:
        out["lat"], out["lon"] = float(loc["lat"]), float(loc["lng"])
    out["map_address"] = L.get("addressFull") or L.get("address") or ""
    facts = [a["amenity"] for a in L.get("amenitiesWithSubcategories") or [] if a.get("amenity")]
    facts += L.get("uniqueHighlights") or []
    for p in L.get("parking") or []:
        bits = [p.get("type"), p.get("comments"), p.get("perSpaceFee") and f"fee {p['perSpaceFee']}"]
        bits = [str(x) for x in bits if x and x != "None"]
        if bits:
            facts.append("Parking: " + ", ".join(bits))
    for fp in L.get("floorPlans") or []:
        if (fp.get("bedCount") or 0) >= 2 and fp.get("amenities"):
            facts.append(f"Floor plan {fp.get('name') or fp.get('bedsAndBathsText')}: " + ", ".join(fp["amenities"]))
    out["description"] = "\n".join([(L.get("description") or "").strip(), ""] + list(dict.fromkeys(facts))).strip()
    tags = [L.get("bedText"), L.get("bathText"), L.get("squareFeetText")]
    out["tags"] = [t for t in tags if t] + [a.lower() for a in L.get("amenitiesHighlighted") or []]
    out["photo_urls"] = [f"https://i.rent.com/t_w_webp_w1440/{p['id']}" for p in L.get("photos") or [] if p.get("id")]
    return out


SITES = {"trulia.com": _trulia, "zillow.com": _zillow, "rent.com": _rent_com}


def parse(html, url, source):
    """Return the detail dict for one listing page: lat, lon, map_address, description, tags,
    posted, photo_urls. Falls back to the generic parser when a site parser fails."""
    if source == "craigslist":
        return _craigslist(BeautifulSoup(html, "html.parser"), html)
    host = urlsplit(url).netloc.lower()
    site = next((s for s in SITES if host == s or host.endswith("." + s)), None)
    if site and not (site == "zillow.com" and "/apartments/" not in url):
        try:
            out = SITES[site](html)
            if out.get("description"):
                return out
            print(f"enrich: {site} parser found no description at {url}", file=sys.stderr)
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            print(f"enrich: {site} parser failed at {url}: {type(e).__name__} {e}", file=sys.stderr)
    return _generic(html, url)


def enrich(listing, photos=True, max_photos=100):
    """Return the cached or freshly fetched extras for a listing dict from candidates.json.
    With photos=False it skips downloading the full-size photos (they come on a later call)."""
    lid = listing["id"]
    path = os.path.join(CACHE, lid + ".json")
    if os.path.exists(path):
        out = json.load(open(path))
        if photos and not out.get("photos_done"):
            _download(listing, out, max_photos)
            json.dump(out, open(path, "w"), indent=1)
        return out
    os.makedirs(os.path.join(CACHE, lid), exist_ok=True)
    try:
        html = fetch(listing["url"])
    except Exception as e:
        return {"error": str(e)[:200], "photo_files": listing.get("photo_files", [])}
    out = parse(html, listing["url"], listing["source"])
    if photos:
        _download(listing, out, max_photos)
    json.dump(out, open(path, "w"), indent=1)
    return out


def _download(listing, out, max_photos):
    files = []
    for i, u in enumerate(out.get("photo_urls", [])[:max_photos]):
        p = os.path.join(CACHE, listing["id"], f"{i:02d}.jpg")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if os.path.exists(p) or download(u, p):
            files.append(p)
    out["photo_files"] = files or listing.get("photo_files", [])
    out["photos_done"] = True
