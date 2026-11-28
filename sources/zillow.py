"""Zillow rentals. Reads search results embedded in the page's __NEXT_DATA__ JSON."""
from .common import (fetch, embedded_json, walk, Listing, to_int, to_float, absolute,
                     collect_image_urls, extract_generic, cli)

SOURCE = "zillow"


def _photos(r):
    comp = r.get("carouselPhotosComposable") or {}
    base = comp.get("baseUrl")
    if base:
        keys = [p.get("photoKey") for p in comp.get("photoData") or [] if p.get("photoKey")]
        return [base.replace("{photoKey}", k).replace("-p_e.jpg", "-cc_ft_960.jpg") for k in keys]
    return collect_image_urls(r.get("carouselPhotos") or r.get("imgSrc"))


def _from_result(r, base):
    url = absolute(base, r.get("detailUrl", ""))
    addr = r.get("address") or r.get("addressStreet") or ""
    if r.get("addressZipcode") and r["addressZipcode"] not in addr:
        addr = f"{addr} {r['addressZipcode']}"
    photos = _photos(r)
    units = r.get("units") or []
    if units:  # apartment building: one row per qualifying unit type
        out = []
        for u in units:
            beds = to_float(u.get("beds"))
            out.append(Listing(SOURCE, url, title=r.get("buildingName") or addr, price=to_int(u.get("price")),
                               beds=beds, address=addr, photos=photos[:10]))
        good = [l for l in out if l.price and (l.beds or 0) >= 2]
        return [min(good, key=lambda l: l.price)] if good else []
    return [Listing(SOURCE, url, title=r.get("statusText", ""), address=addr,
                    price=to_int(r.get("unformattedPrice") or r.get("price")),
                    beds=to_float(r.get("beds")), baths=to_float(r.get("baths")), photos=photos[:10])]


def search(url):
    html = fetch(url)
    _, blobs = embedded_json(html)
    out = []
    for blob in blobs:
        for d in walk(blob):
            if isinstance(d.get("listResults"), list):
                for r in d["listResults"]:
                    out += _from_result(r, url)
    return out or extract_generic(html, url, SOURCE)


if __name__ == "__main__":
    cli(SOURCE, search)
