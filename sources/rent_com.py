"""Rent.com. Reads search results from the page's __NEXT_DATA__ JSON.

One listing per building, priced at its cheapest unit with 2 or more bedrooms.
"""
from .common import (fetch, embedded_json, walk, Listing, absolute, to_float, extract_generic, cli)

SOURCE = "rent_com"
PHOTO = "https://i.rent.com/t_3x2_fixed_webp_lg/{}"


def search(url):
    html = fetch(url)
    _, blobs = embedded_json(html)
    found = {}
    for blob in blobs:
        for d in walk(blob):
            if "bedCountData" not in d or not d.get("urlPathname"):
                continue
            u = absolute(url, d["urlPathname"])
            prices = [(b["beds"], b["prices"]["low"]) for b in d.get("bedCountData") or []
                      if (b.get("beds") or 0) >= 2 and (b.get("prices") or {}).get("low")]
            if u in found or not prices:
                continue
            beds, price = min(prices, key=lambda p: p[1])
            photos = [PHOTO.format(p["id"]) for p in d.get("photos") or [] if p.get("id")]
            found[u] = Listing(SOURCE, u, title=d.get("name") or "", price=int(price),
                               beds=float(beds), baths=to_float(d.get("bathText")),
                               address=d.get("addressFull") or d.get("address") or "",
                               photos=photos[:10])
    return list(found.values()) or extract_generic(html, url, SOURCE)


if __name__ == "__main__":
    cli(SOURCE, search)
