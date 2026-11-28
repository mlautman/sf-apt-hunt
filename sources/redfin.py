"""Redfin rentals. Parses the server-rendered home cards on the search page."""
import re

from .common import fetch, embedded_json, walk, Listing, to_int, absolute, beds_baths_from_text, extract_generic, cli

SOURCE = "redfin"


def search(url):
    html = fetch(url)
    soup, blobs = embedded_json(html)
    ld_price = {d["url"]: to_int((d.get("offers") or {}).get("price"))
                for b in blobs for d in walk(b) if d.get("@type") == "Product" and d.get("url")}
    found = {}
    for card in soup.select('[data-rf-test-name="basicNode-homeCard"]'):
        a = card.find("a", href=True)
        if not a:
            continue
        u = absolute(url, a["href"])
        if u in found:
            continue
        label = re.sub(r"^Property at |, \[object Object\]$", "", card.get("aria-label", ""))
        beds, baths = beds_baths_from_text(label)
        price_el = card.select_one(".bp-Homecard__Price--value")
        address = re.sub(r",?\s*\d+ beds?.*$", "", label)
        photos = [i["src"] for i in card.find_all("img", src=True) if "cdn-redfin.com/photo" in i["src"]]
        found[u] = Listing(SOURCE, u, title=card.get("title", ""),
                           price=to_int(price_el.get_text() if price_el else None) or ld_price.get(u),
                           beds=beds, baths=baths, address=address, photos=photos[:10])
    return list(found.values()) or extract_generic(html, url, SOURCE)


if __name__ == "__main__":
    cli(SOURCE, search)
