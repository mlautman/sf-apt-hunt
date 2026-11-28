"""Shared helpers: fetching, generic listing extraction, photo extraction."""
import json
import random
import re
import sys
import time
from dataclasses import dataclass, field, asdict
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
BLOCK_MARKERS = ("captcha", "press & hold", "access denied", "are you a human",
                 "px-captcha", "cf-chl", "verify you are human", "host_not_allowed",
                 "awswafintegration")

_session = requests.Session()
_session.headers.update(HEADERS)


class Blocked(Exception):
    """Site refused the request (bot wall, 403/429, or sandbox network block)."""


def fetch(url, timeout=25, polite=True):
    if polite:
        time.sleep(random.uniform(1.0, 2.0))
    r = _session.get(url, timeout=timeout)
    deny = r.headers.get("x-deny-reason", "")
    low = r.text[:30000].lower()
    if deny or r.status_code in (403, 429) or (
            len(r.text) < 60000 and any(m in low for m in BLOCK_MARKERS)):
        raise Blocked(f"HTTP {r.status_code}{' ' + deny if deny else ''} at {url}")
    r.raise_for_status()
    return r.text


@dataclass
class Listing:
    source: str
    url: str
    title: str = ""
    price: int | None = None
    beds: float | None = None
    baths: float | None = None
    address: str = ""
    location_text: str = ""
    photos: list = field(default_factory=list)
    furnished: bool | None = None

    def to_dict(self):
        return asdict(self)


# ---------- small parsers ----------
def to_int(val):
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return int(val)
    m = re.search(r"\d[\d,]*", str(val))
    return int(m.group().replace(",", "")) if m else None


def to_float(val):
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).lower()
    if "studio" in s:
        return 0.0
    m = re.search(r"\d+(?:\.\d+)?", s)
    return float(m.group()) if m else None


def beds_baths_from_text(text):
    """Parse '2br', '2BR / 1Ba', '2 bd 1 ba', '2 beds, 1.5 baths'."""
    t = text.lower()
    beds = baths = None
    m = re.search(r"(\d+)\s*(?:br|bd|bed|beds|bedrooms?)\b", t)
    if m:
        beds = float(m.group(1))
    m = re.search(r"(\d+(?:\.\d)?)\s*(?:ba|bath|baths|bathrooms?)\b", t)
    if m:
        baths = float(m.group(1))
    return beds, baths


def canonical_url(url):
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc.lower().removeprefix("www."), p.path.rstrip("/"), "", ""))


def absolute(base, href):
    return urljoin(base, href)


# ---------- embedded JSON ----------
def walk(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)


def first(d, keys):
    for k in keys:
        v = d.get(k)
        if v not in (None, "", [], {}):
            return v
    return None


def embedded_json(html):
    soup = BeautifulSoup(html, "html.parser")
    blobs = []
    for s in soup.find_all("script"):
        t = (s.get("type") or "").lower()
        if "json" not in t and s.get("id") != "__NEXT_DATA__":
            continue
        txt = s.string or s.get_text() or ""
        try:
            blobs.append(json.loads(txt))
        except Exception:
            pass
    return soup, blobs


URL_KEYS = ("detailUrl", "listingUrl", "pdpUrl", "permalink", "url", "href", "link", "path")
PRICE_KEYS = ("unformattedPrice", "price", "rent", "monthlyRent", "minPrice", "min_price",
              "priceMin", "formattedPrice", "priceLabel", "lowPrice", "amount")
BED_KEYS = ("beds", "bedrooms", "bedroomCount", "numberOfBedrooms", "numberOfRooms", "minBeds", "min_bedrooms")
BATH_KEYS = ("baths", "bathrooms", "bathroomCount", "numberOfBathroomsTotal", "minBaths", "min_bathrooms")
ADDR_KEYS = ("address", "formattedAddress", "addressStreet", "streetAddress", "displayAddress")
TITLE_KEYS = ("title", "name", "headline", "statusText")
IMG_KEYS = ("carouselPhotos", "photos", "images", "image", "imgSrc", "imageUrl", "photo",
            "thumbnail", "media", "primaryPhoto", "contentUrl")
IMG_EXT = re.compile(r"\.(jpe?g|webp|png)(\?|$)", re.I)
JUNK_IMG = re.compile(r"logo|icon|sprite|avatar|badge|placeholder|maps\.googleapis|staticmap|"
                      r"_50x50|_300x300|1x1|pixel|favicon", re.I)


def price_of(v):
    if isinstance(v, dict):
        return price_of(first(v, ("price", "amount", "value", "min", "lowPrice")))
    return to_int(v)


def address_of(v):
    if isinstance(v, dict):
        parts = [v.get(k) for k in ("streetAddress", "addressLocality", "postalCode",
                                    "street", "city", "zipcode", "zip")]
        return ", ".join(str(p) for p in parts if p)
    return str(v) if v else ""


def collect_image_urls(v, out=None):
    out = [] if out is None else out
    if isinstance(v, str):
        if v.startswith("http") and (IMG_EXT.search(v) or "photo" in v or "image" in v) and not JUNK_IMG.search(v):
            out.append(v)
    elif isinstance(v, dict):
        for k in ("url", "src", "contentUrl", "href", "large", "full", "original"):
            if k in v:
                collect_image_urls(v[k], out)
        if "mixedSources" in v:  # Zillow
            for fmt in v["mixedSources"].values():
                if fmt:
                    collect_image_urls(fmt[-1], out)
    elif isinstance(v, list):
        for x in v:
            collect_image_urls(x, out)
    return out


def extract_generic(html, base_url, source):
    """Find listing-shaped objects in JSON-LD / __NEXT_DATA__ / JSON script tags."""
    _, blobs = embedded_json(html)
    found = {}
    base_host = urlsplit(base_url).netloc.removeprefix("www.")
    for blob in blobs:
        for d in walk(blob):
            u = first(d, URL_KEYS)
            if not isinstance(u, str) or IMG_EXT.search(u):
                continue
            price = price_of(first(d, PRICE_KEYS)) or price_of(d.get("offers"))
            if not price or not (800 <= price <= 25000):
                continue
            url = absolute(base_url, u)
            if base_host not in urlsplit(url).netloc:
                continue
            key = canonical_url(url)
            if key in found:
                continue
            title = first(d, TITLE_KEYS) or ""
            addr = address_of(first(d, ADDR_KEYS))
            beds = to_float(first(d, BED_KEYS))
            baths = to_float(first(d, BATH_KEYS))
            if beds is None or baths is None:
                b2, ba2 = beds_baths_from_text(f"{title} {addr}")
                beds = beds if beds is not None else b2
                baths = baths if baths is not None else ba2
            photos = collect_image_urls(first(d, IMG_KEYS))
            found[key] = Listing(source, url, title=str(title)[:200], price=price, beds=beds,
                                 baths=baths, address=addr, photos=photos[:10])
    return list(found.values())


# ---------- detail pages ----------
def normalize_photo(url):
    # Craigslist: upgrade thumbnails to large size
    return re.sub(r"_(?:50x50c|300x300|600x450)\.jpg", "_1200x900.jpg", url)


def detail_info(html, base_url):
    """Return (photo_urls, location_text, beds, baths) from a listing page."""
    soup, blobs = embedded_json(html)
    urls = []
    for blob in blobs:
        for d in walk(blob):
            v = first(d, IMG_KEYS)
            if v:
                collect_image_urls(v, urls)
    for m in soup.find_all("meta", attrs={"property": "og:image"}):
        if m.get("content"):
            urls.append(m["content"])
    for img in soup.find_all("img"):
        src = img.get("data-src") or img.get("src") or ""
        if src.startswith("http"):
            urls.append(src)
    urls += re.findall(r'https://images\.craigslist\.org/[^"\'\s]+?\.jpg', html)

    photos, seen = [], set()
    for u in urls:
        u = normalize_photo(u)
        if JUNK_IMG.search(u) or not (IMG_EXT.search(u) or "photo" in u):
            continue
        k = canonical_url(u)
        if k not in seen:
            seen.add(k)
            photos.append(u)

    loc_bits = []
    if soup.title:
        loc_bits.append(soup.title.get_text(" ", strip=True))
    for sel in ("h1", ".mapaddress", ".postingtitletext", "[data-testid*=address]", ".address"):
        for el in soup.select(sel)[:3]:
            loc_bits.append(el.get_text(" ", strip=True))
    for name in ("description", "og:title", "og:description"):
        m = soup.find("meta", attrs={"name": name}) or soup.find("meta", attrs={"property": name})
        if m and m.get("content"):
            loc_bits.append(m["content"])
    for blob in blobs:
        for d in walk(blob):
            if "postalCode" in d or "streetAddress" in d:
                loc_bits.append(address_of(d))
    attr_text = " ".join(el.get_text(" ", strip=True) for el in soup.select(".attrgroup, .housing")[:4])
    beds, baths = beds_baths_from_text(attr_text + " " + " ".join(loc_bits))
    body = soup.select_one("#postingbody, [data-testid*=description], .description")
    details = (attr_text + " | " + (body.get_text(" ", strip=True) if body else ""))[:3000]
    return photos, " | ".join(b for b in loc_bits if b)[:1500], beds, baths, details


def download(url, path, min_bytes=8000):
    try:
        r = _session.get(url, timeout=20)
        if r.ok and len(r.content) >= min_bytes and r.headers.get("content-type", "").startswith("image"):
            with open(path, "wb") as f:
                f.write(r.content)
            return True
    except requests.RequestException:
        pass
    return False


# ---------- standalone CLI for each source module ----------
def cli(source, search_fn):
    """`python -m sources.<name> [URL ...]` — defaults to URLs in config.json."""
    urls = sys.argv[1:]
    if not urls:
        with open("config.json") as f:
            urls = json.load(f)["sources"].get(source, {}).get("urls", [])
    if not urls:
        print(f"No URLs for {source}. Pass one or add it to config.json.")
        return
    for u in urls:
        try:
            res = search_fn(u)
            print(f"{u}\n  -> {len(res)} listings")
            for l in res[:10]:
                print(f"  ${l.price}  {l.beds}bd/{l.baths}ba  {l.title or l.address}  {l.url}")
        except Blocked as e:
            print(f"BLOCKED: {e}")
