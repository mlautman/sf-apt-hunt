"""Weekday transit time to work, from Transitous (free public router on real Bay Area schedules).

Asks for trips that arrive by the configured time on the next weekday and keeps the shortest.
Cached in commute/<lat>,<lon>.json.
"""
import json
import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests

API = "https://api.transitous.org/api/v1/plan"
CACHE = "commute"
TZ = ZoneInfo("America/Los_Angeles")
NAMES = {"WALK": "walk", "BUS": "bus", "TRAM": "Muni", "SUBWAY": "BART", "RAIL": "train", "FERRY": "ferry", "CABLE_CAR": "cable car"}


def _next_weekday():
    d = date.today() + timedelta(days=1)
    while d.weekday() > 4:
        d += timedelta(days=1)
    return d


def transit(lat, lon, cfg):
    """Return {"minutes": n, "leave": "8:33am", "route": "Muni N → BART → bus Hollis"} or {"error": ...}."""
    key = f"{lat:.4f},{lon:.4f}"
    path = os.path.join(CACHE, key + ".json")
    if os.path.exists(path):
        return json.load(open(path))
    h, m = cfg["arrive_by_24h"].split(":")
    arrive = datetime.combine(_next_weekday(), datetime.min.time(), TZ).replace(hour=int(h), minute=int(m))
    try:
        r = requests.get(API, timeout=40, headers={"User-Agent": "sf-apt-hunt (personal use)"}, params={
            "fromPlace": f"{lat:.6f},{lon:.6f}", "toPlace": f"{cfg['lat']},{cfg['lon']}",
            "time": arrive.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ"), "arriveBy": "true"})
        r.raise_for_status()
        its = r.json().get("itineraries", [])
    except (requests.RequestException, ValueError) as e:
        return {"error": str(e)[:200]}
    if not its:
        return {"error": "no trip found"}
    best = min(its, key=lambda i: i["duration"])
    legs = [l for l in best["legs"] if l["mode"] != "WALK"]
    route = " → ".join(f"{NAMES.get(l['mode'], l['mode'].lower())} {l.get('routeShortName') or ''}".strip() for l in legs)
    start = datetime.fromisoformat(best["startTime"].replace("Z", "+00:00")).astimezone(TZ)
    out = {"minutes": round(best["duration"] / 60), "leave": start.strftime("%-I:%M%p").lower(),
           "route": route or "walk", "transfers": max(0, len(legs) - 1)}
    os.makedirs(CACHE, exist_ok=True)
    json.dump(out, open(path, "w"))
    return out


def drive(lat, lon, cfg):
    """Return {"minutes": n, "miles": x} for driving with no traffic (OSRM), or {"error": ...}."""
    key = f"drive_{lat:.4f},{lon:.4f}"
    path = os.path.join(CACHE, key + ".json")
    if os.path.exists(path):
        return json.load(open(path))
    url = f"https://router.project-osrm.org/route/v1/driving/{lon:.6f},{lat:.6f};{cfg['lon']},{cfg['lat']}"
    try:
        r = requests.get(url, timeout=30, headers={"User-Agent": "sf-apt-hunt (personal use)"}, params={"overview": "false"})
        r.raise_for_status()
        route = r.json()["routes"][0]
    except (requests.RequestException, ValueError, KeyError, IndexError) as e:
        return {"error": str(e)[:200]}
    out = {"minutes": round(route["duration"] / 60), "miles": round(route["distance"] / 1609.34, 1)}
    os.makedirs(CACHE, exist_ok=True)
    json.dump(out, open(path, "w"))
    return out


def bonus(minutes, steps):
    """Score change for a commute, from the config's [[max_minutes, points], ...] steps."""
    for max_min, pts in steps:
        if minutes <= max_min:
            return pts
    return steps[-1][1]
