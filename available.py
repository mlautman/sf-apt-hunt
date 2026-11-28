"""Is a listing still on the market? Reopens its page; no tokens, a few seconds each."""
import requests

from sources.common import HEADERS

GONE = ("this posting has been deleted", "this posting has expired", "flagged for removal",
        "no longer available", "off market", "listing has been removed", "this home is no longer")


def still_listed(url):
    """True if the page loads and does not say the post is gone. Network errors count as listed."""
    try:
        r = requests.get(url, headers=HEADERS, timeout=20)
    except requests.RequestException:
        return True
    if r.status_code in (404, 410):
        return False
    if r.status_code != 200:
        return True
    text = r.text[:200000].lower()
    return not any(g in text for g in GONE)
