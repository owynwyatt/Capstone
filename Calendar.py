"""
Celestial Events Calendar (2026-2030)
------------------------------------
Builds a location-aware astronomical events CSV using:
  - USNO Astronomical Applications API: 
            - lunar phases, seasons/apsides, solar eclipses, and location-specific rise/set times
  - NASA GSFC lunar-eclipse predictions
            - global lunar-eclipse events
  - A small, editable annual meteor-shower dataset
            - for meteor showers, only approximate annual peak dates are included

Install:
    python -m pip install requests timezonefinder

The script asks for latitude/longitude and writes celestial_events_2026_2030.csv.

Important:
- Solar and lunar eclipse dates are global occurrence dates, NOT a claim
  that an eclipse is visible from the entered location.
- Sunrise, sunset, moonrise, and moonset times are location-specific.
- Meteor shower peaks are approximate annual peak dates. Shower activity
  and visibility depend on radiant altitude, Moon, weather, and darkness.

Things To Add: 
- Add local date 
"""

from __future__ import annotations

import csv
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import requests
from timezonefinder import TimezoneFinder

USNO_BASE = "https://aa.usno.navy.mil/api"
START_YEAR = 2026
END_YEAR = 2030
OUTPUT_FILE = "celestial_events_2026_2030.csv"
REQUEST_TIMEOUT = 40

# Approximate annual peak dates (month, day). Update as needed from an
# authoritative annual meteor-shower calendar. Peak dates can shift slightly.
METEOR_SHOWERS = [
    ("Quadrantids", 1, 3, "Strong; short peak"),
    ("Lyrids", 4, 22, "Moderate"),
    ("Eta Aquariids", 5, 6, "Best from southern latitudes"),
    ("Southern Delta Aquariids", 7, 30, "Often active for several weeks"),
    ("Perseids", 8, 12, "Strong; often favorable in the Northern Hemisphere"),
    ("Orionids", 10, 21, "Moderate"),
    ("Southern Taurids", 11, 5, "Long duration; low hourly rate"),
    ("Northern Taurids", 11, 12, "Long duration; low hourly rate"),
    ("Leonids", 11, 17, "Variable activity"),
    ("Geminids", 12, 14, "Usually one of the strongest annual showers"),
    ("Ursids", 12, 22, "Usually modest"),
]

def get_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    payload = response.json()
    if payload.get("error"):
        raise RuntimeError(str(payload["error"]))
    return payload


def make_event(
    event_date: date,
    event_time: str = "",
    category: str = "",
    name: str = "",
    details: str = "",
    source: str = "",
) -> dict[str, str]:
    return {
        "date": event_date.isoformat(),
        "time_local": event_time,
        "category": category,
        "event": name,
        "details": details,
        "source": source,
    }


def parse_usno_date_time(item: dict[str, Any], tz: ZoneInfo) -> tuple[date, str]:
    """Convert USNO's UTC/UT1-like date/time fields to the chosen local zone."""
    y, m, d = int(item["year"]), int(item["month"]), int(item["day"])
    raw_time = str(item.get("time", "")).strip()
    if not raw_time or raw_time.lower() in {"null", "none"}:
        return date(y, m, d), ""
    # USNO phase/seasons times are documented as UT/UTC-like values.
    try:
        hh, mm, *ss = raw_time.split(":")
        second = int(float(ss[0])) if ss else 0
        dt_utc = datetime(y, m, d, int(hh), int(mm), second, tzinfo=timezone.utc)
        local = dt_utc.astimezone(tz)
        return local.date(), local.strftime("%I:%M %p %Z")
    except (ValueError, TypeError):
        return date(y, m, d), raw_time


def fetch_moon_phases(year: int, tz: ZoneInfo) -> list[dict[str, str]]:
    data = get_json(f"{USNO_BASE}/moon/phases/year", {"year": year})
    events = []
    for phase in data.get("phasedata", []):
        local_date, local_time = parse_usno_date_time(phase, tz)
        events.append(make_event(
            local_date, local_time, "Lunar phase",
            str(phase.get("phase", "Moon phase")),
            "Primary lunar phase; date/time converted from USNO time.",
            "USNO Astronomical Applications API",
        ))
    return events


def fetch_seasons(year: int, tz: ZoneInfo) -> list[dict[str, str]]:
    data = get_json(f"{USNO_BASE}/seasons", {"year": year})
    events = []
    for item in data.get("data", []):
        local_date, local_time = parse_usno_date_time(item, tz)
        phenomenon = str(item.get("phenom", "Seasonal event"))
        events.append(make_event(
            local_date, local_time, "Season / Earth-Sun event",
            phenomenon,
            "Global astronomical event; not location-specific.",
            "USNO Astronomical Applications API",
        ))
    return events


def fetch_solar_eclipses(year: int) -> list[dict[str, str]]:
    data = get_json(f"{USNO_BASE}/eclipses/solar/year", {"year": year})
    events = []
    for eclipse in data.get("eclipses_in_year", []):
        y, m, d = int(eclipse["year"]), int(eclipse["month"]), int(eclipse["day"])
        events.append(make_event(
            date(y, m, d), "", "Solar eclipse",
            str(eclipse.get("event", "Solar eclipse")),
            "Global eclipse occurrence. This does NOT establish visibility at your location.",
            "USNO Astronomical Applications API",
        ))
    return events


def add_meteor_showers(year: int) -> list[dict[str, str]]:
    events = []
    for name, month, day, note in METEOR_SHOWERS:
        try:
            shower_date = date(year, month, day)
        except ValueError:
            continue
        events.append(make_event(
            shower_date, "", "Meteor shower",
            f"{name} peak",
            f"Approximate annual peak: {note}. Check a current shower forecast before observing.",
            "Curated annual meteor-shower dataset (editable in script)",
        ))
    return events



# NASA lunar-eclipse predictions for 2026-2030.
# Greatest-eclipse times are UTC; dates/times are converted to the entered
# location's time zone before they are written to the CSV.
LUNAR_ECLIPSES = [
    (2026, 3, 3, "11:34:52", "Total"),
    (2026, 8, 28, "04:14:04", "Partial"),
    (2027, 2, 20, "23:14:06", "Penumbral"),
    (2027, 7, 18, "16:04:09", "Penumbral"),
    (2027, 8, 17, "07:14:59", "Penumbral"),
    (2028, 1, 12, "04:14:13", "Partial"),
    (2028, 7, 6, "18:20:57", "Partial"),
    (2028, 12, 31, "16:53:15", "Total"),
    (2029, 6, 26, "03:23:22", "Total"),
    (2029, 12, 20, "22:43:12", "Total"),
    (2030, 6, 15, "18:34:34", "Partial"),
    (2030, 12, 9, "22:28:51", "Penumbral"),
]


def add_lunar_eclipses(year: int, tz: ZoneInfo) -> list[dict[str, str]]:
    """Add NASA-published global lunar-eclipse dates and greatest-eclipse times."""
    events = []
    for eclipse_year, month, day, utc_time, eclipse_type in LUNAR_ECLIPSES:
        if eclipse_year != year:
            continue
        hour, minute, second = map(int, utc_time.split(":"))
        utc_dt = datetime(
            eclipse_year, month, day, hour, minute, second,
            tzinfo=timezone.utc,
        )
        local_dt = utc_dt.astimezone(tz)
        events.append(make_event(
            local_dt.date(),
            local_dt.strftime("%I:%M %p %Z"),
            "Lunar eclipse",
            f"{eclipse_type} lunar eclipse",
            "Global eclipse occurrence; visibility depends on location and "
            "whether the Moon is above the horizon. Time is greatest eclipse.",
            "NASA GSFC Lunar Eclipse Predictions",
        ))
    return events


def validate_coordinates(latitude: float, longitude: float) -> None:
    if not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90.")
    if not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180.")


def main() -> None:
    print("\nCELESTIAL EVENTS CALENDAR — 2026 through 2030\n")
    try:
        latitude = float(input("Enter latitude (north positive): ").strip())
        longitude = float(input("Enter longitude (east positive): ").strip())
        validate_coordinates(latitude, longitude)
    except ValueError as exc:
        print(f"Invalid coordinates: {exc}")
        sys.exit(1)

    elevation_text = input("Elevation in meters [0]: ").strip()
    elevation = int(elevation_text) if elevation_text else 0

    finder = TimezoneFinder()
    timezone_name = finder.timezone_at(lat=latitude, lng=longitude)
    if not timezone_name:
        print("Could not determine a time zone from those coordinates.")
        print("Please check that the coordinates are on land or use a nearby point.")
        sys.exit(1)
    local_tz = ZoneInfo(timezone_name)

    print(f"\nTime zone detected: {timezone_name}")
    print(f"Collecting events for {latitude}, {longitude}...")
    all_events: list[dict[str, str]] = []

    for year in range(START_YEAR, END_YEAR + 1):
        print(f"\nProcessing {year}...")
        for label, function in [
            ("Moon phases", lambda y=year: fetch_moon_phases(y, local_tz)),
            ("Seasons and apsides", lambda y=year: fetch_seasons(y, local_tz)),
            ("Solar eclipses", lambda y=year: fetch_solar_eclipses(y)),
            ("Lunar eclipses", lambda y=year: add_lunar_eclipses(y, local_tz)),
            ("Meteor showers", lambda y=year: add_meteor_showers(y)),
        ]:
            try:
                new_events = function()
                all_events.extend(new_events)
                print(f"  {label}: {len(new_events)} events")
            except Exception as exc:
                print(f"  Warning: {label} failed for {year}: {exc}")

    all_events.sort(key=lambda e: (e["date"], e["time_local"], e["category"], e["event"]))

    if not all_events:
        print("\nNo events were retrieved. Check your internet connection and try again.")
        sys.exit(1)

    output_path = Path(OUTPUT_FILE)
    fieldnames = ["date", "time_local", "category", "event", "details", "source"]
    with output_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_events)

    print("\n" + "=" * 72)
    print(f"Saved {len(all_events)} events to: {output_path.resolve()}")
    print(f"Location: {latitude}, {longitude} ({timezone_name})")
    print("=" * 72)

    print("\nUpcoming events (first 20):")
    for event in all_events[:20]:
        time_label = f" at {event['time_local']}" if event["time_local"] else ""
        print(f"{event['date']}{time_label} | {event['category']} | {event['event']}")


if __name__ == "__main__":
    main()
