"""Find the same unit posted on more than one site, and fold the copies into one listing."""
import math
import re

SKIP = {"bed", "beds", "br", "bd", "bath", "ba", "sq", "ft", "unit", "apt"}


def street_key(address):
    """'1040 Ashbury Street #1, SF' -> '1040 ashbury'. None if there is no house number."""
    for num, word in re.findall(r"\b(\d{1,5})[a-z]?(?:-\d{1,5})?\s+([a-z0-9]+)", (address or "").lower()):
        if word not in SKIP:
            return num + " " + re.sub(r"(st|nd|rd|th)$", "", word) if word[:1].isdigit() else num + " " + word
    return None


def meters(a, b):
    dy = (a["lat"] - b["lat"]) * 111000
    dx = (a["lon"] - b["lon"]) * 111000 * math.cos(math.radians(a["lat"]))
    return math.hypot(dx, dy)


def same_unit(a, b):
    if a["beds"] != b["beds"]:
        return False
    gap = abs(a["price"] - b["price"]) / max(a["price"], b["price"])
    ka, kb = street_key(a.get("address")), street_key(b.get("address"))
    if ka and ka == kb and gap <= 0.10:
        return True
    if a.get("lat") and b.get("lat") and meters(a, b) <= 50 and gap <= 0.05:
        return True
    return False


def fold(store, new_ids):
    """Merge copies in store (dict id -> listing). The best-scored copy stays and lists the
    others under also_on. A unit already stored under any copy is not new. Returns ids removed."""
    order = sorted(store.values(), key=lambda o: (-o["overall"], -len(o.get("photos", []))))
    removed = []
    for i, keep in enumerate(order):
        if keep["id"] in removed:
            continue
        for other in order[i + 1:]:
            if other["id"] in removed or not same_unit(keep, other):
                continue
            links = keep.setdefault("also_on", [])
            for l in [{"source": other["source"], "url": other["url"]}] + other.get("also_on", []):
                if l["url"] != keep["url"] and l not in links:
                    links.append(l)
            keep["first_seen"] = min(keep.get("first_seen", ""), other.get("first_seen", "")) or keep.get("first_seen")
            if other["id"] not in new_ids and keep["id"] in new_ids:
                new_ids.remove(keep["id"])
            removed.append(other["id"])
    for lid in removed:
        store.pop(lid, None)
        if lid in new_ids:
            new_ids.remove(lid)
    return removed
