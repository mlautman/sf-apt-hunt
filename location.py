"""Location facts for one listing and the score change they cause.

Used by prefilter.py (before photo scoring) and build_page.py (after), so both apply
the same crime and commute adjustment.
"""
from commute import bonus, drive_traffic, transit
from crime import level, nearby
from enrich import enrich


def context(listing, cfg, photos=True):
    """Return {"e", "crime", "trip", "car", "adjust"}; adjust is added to the photo score."""
    e = enrich(listing, photos=photos)
    crime, trip, car = None, {"error": "no map point"}, {"error": "no map point"}
    adjust = 0
    if e.get("lat"):
        crime = nearby(e["lat"], e["lon"], cfg["crime"]["radius_m"])
        crime["level"] = level(crime["total"], cfg["crime"])
        adjust -= cfg["crime"]["penalty"].get(crime["level"], 0)
        trip = transit(e["lat"], e["lon"], cfg["commute"])
        car = drive_traffic(e["lat"], e["lon"], cfg["commute"])
        if car.get("minutes"):
            adjust += bonus(car["minutes"], cfg["commute"]["drive_score_steps"])
    return {"e": e, "crime": crime, "trip": trip, "car": car, "adjust": adjust}


def final_score(photo_score, adjust):
    return max(1, min(10, photo_score + adjust))
