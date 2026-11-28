"""Trulia rentals. Reads search results from the page's __NEXT_DATA__ JSON."""
from .common import (fetch, embedded_json, walk, Listing, to_int, to_float, absolute,
                     extract_generic, cli)

SOURCE = "trulia"


def _photos(media):
    out = []
    for p in (media or {}).get("photos") or []:
        u = (p.get("url") or {})
        u = u.get("medium") or u.get("small")
        if u:
            out.append(u.replace("/thumbs_4/", "/thumbs_6/").replace("/thumbs_3/", "/thumbs_6/"))
    return out


def search(url):
    html = fetch(url)
    _, blobs = embedded_json(html)
    found = {}
    for blob in blobs:
        for d in walk(blob):
            if d.get("__typename") != "HOME_Property" and not ("homeUrl" in d and "bedrooms" in d):
                continue
            href = d.get("url") or d.get("homeUrl")
            if not isinstance(href, str):
                continue
            u = absolute(url, href)
            if u in found:
                continue
            loc = d.get("location") or {}
            price = d.get("price") or {}
            found[u] = Listing(
                SOURCE, u, title=loc.get("partialLocation") or "",
                price=to_int(price.get("price") or price.get("formattedPrice")),
                beds=to_float((d.get("bedrooms") or {}).get("value") or (d.get("bedrooms") or {}).get("formattedValue")),
                baths=to_float((d.get("bathrooms") or {}).get("value") or (d.get("bathrooms") or {}).get("formattedValue")),
                address=loc.get("fullLocation") or loc.get("formattedLocation") or "",
                location_text=" ".join(str(x) for x in (loc.get("neighborhoodName"), loc.get("zipCode")) if x),
                photos=_photos(d.get("media"))[:10])
    return list(found.values()) or extract_generic(html, url, SOURCE)


if __name__ == "__main__":
    cli(SOURCE, search)
