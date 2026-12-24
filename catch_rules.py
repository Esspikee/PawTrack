"""Rules every catch must pass, plus the location blurring shown to other players.

GPS readings come from the player's device, so these checks stop casual cheating;
they cannot prove that a modified phone is telling the truth.
"""
import math
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import config

EARTH_RADIUS_M = 6_371_000


def as_utc(value: datetime) -> datetime:
    """SQLite returns naive datetimes; everything we store is UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def local_date(moment: datetime, zone_name: str | None = None) -> date:
    """The calendar day for a player, whose day must not end at midnight in London."""
    for name in (zone_name, config.DEFAULT_TIMEZONE):
        try:
            return as_utc(moment).astimezone(ZoneInfo(name)).date()
        except (TypeError, ValueError, OSError, ZoneInfoNotFoundError):
            continue
    return as_utc(moment).date()


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    h = (
        math.sin((p2 - p1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(min(1, h)))


def minimum_travel_time(meters: float) -> timedelta:
    """City trips at up to 120 km/h; beyond 100 km a flight at 900 km/h is plausible."""
    km = max(0.0, meters / 1000 - 1)  # 1 km of slack for GPS jumps.
    if km <= 100:
        return timedelta(hours=km / 120)
    return timedelta(hours=max(100 / 120, km / 900))


def is_near(place: tuple[float, float], latitude: float, longitude: float, accuracy: float) -> bool:
    return distance_m(*place, latitude, longitude) <= config.CATCH_RADIUS_M + min(accuracy, 100)


def approximate_location(latitude: float, longitude: float) -> tuple[float, float]:
    """The middle of the circular zone other players see instead of the exact place.

    The world is divided into fixed squares that just fit in a circle of
    ZONE_DIAMETER_M, and every place in a square gives the same middle. So the
    real place can be anywhere in the square, and asking repeatedly tells no more.
    """
    lat_step = math.degrees(config.ZONE_DIAMETER_M / math.sqrt(2) / EARTH_RADIUS_M)
    south = math.floor(latitude / lat_step) * lat_step
    lon_step = lat_step / max(0.05, math.cos(math.radians(south)))
    lat = min(90.0, south + lat_step / 2)
    lon = min(180.0, max(-180.0, (math.floor(longitude / lon_step) + 0.5) * lon_step))
    return round(lat, 6), round(lon, 6)
