"""Furnished Finder: generic parser (JSON-LD / embedded JSON). Paste your filtered search URL into config.json."""
from .common import fetch, extract_generic, cli

SOURCE = "furnishedfinder"


def search(url):
    out = extract_generic(fetch(url), url, SOURCE)
    for l in out:
        l.furnished = True
    return out


if __name__ == "__main__":
    cli(SOURCE, search)
