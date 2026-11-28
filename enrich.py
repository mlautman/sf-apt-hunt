"""Collect everything the review page shows for one listing: all photos, full text, map point.

Results are cached in enrich/<id>.json and enrich/<id>/NN.jpg, so a listing is fetched once.
"""
import json
import os
import re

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
    soup = BeautifulSoup(html, "html.parser")
    out = _craigslist(soup, html) if listing["source"] == "craigslist" else _generic(html, listing["url"])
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
