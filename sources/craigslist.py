"""Craigslist SF apartments. Parses the static (no-JS) search results."""
from bs4 import BeautifulSoup
from .common import fetch, Listing, to_int, absolute, beds_baths_from_text, extract_generic, cli

SOURCE = "craigslist"


def search(url):
    html = fetch(url)
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for li in soup.select("li.cl-static-search-result, li.cl-search-result"):
        a = li.find("a", href=True)
        if not a:
            continue
        title_el = li.select_one(".title, .label, .posting-title")
        title = (title_el or a).get_text(" ", strip=True) or li.get("title", "")
        price_el = li.select_one(".price, .priceinfo")
        loc_el = li.select_one(".location, .meta")
        beds, baths = beds_baths_from_text(li.get_text(" ", strip=True))
        out.append(Listing(SOURCE, absolute(url, a["href"]), title=title,
                           price=to_int(price_el.get_text() if price_el else None),
                           beds=beds, baths=baths,
                           location_text=loc_el.get_text(" ", strip=True) if loc_el else ""))
    return out or extract_generic(html, url, SOURCE)


if __name__ == "__main__":
    cli(SOURCE, search)
