"""apartments_com: generic parser (JSON-LD / embedded JSON). Paste your filtered search URL into config.json."""
from .common import fetch, extract_generic, cli

SOURCE = "apartments_com"


def search(url):
    out = extract_generic(fetch(url), url, SOURCE)
    return out


if __name__ == "__main__":
    cli(SOURCE, search)
