"""Local calendar boundaries shared by dashboard reports and filters."""

import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def local_zone() -> ZoneInfo | None:
    name = os.environ.get("TZ")
    if name is None:
        name = str(Path("/etc/localtime").resolve())
    key = name.lstrip(":").split("/zoneinfo/")[-1]
    try:
        return ZoneInfo(key)
    except (ValueError, ZoneInfoNotFoundError):
        # A copied zone file or POSIX TZ may have no IANA key. Let the OS
        # resolve each local midnight separately, including DST changes.
        return None


def local_midnight(day: date, zone: ZoneInfo | None) -> str:
    return datetime.combine(day, datetime.min.time(), zone).astimezone(UTC).isoformat()


def period_bounds(first: date, last: date) -> tuple[str, str, str]:
    zone = local_zone()
    name = zone.key if zone else "Local time"
    return name, local_midnight(first, zone), local_midnight(last + timedelta(days=1), zone)


def today_bounds() -> tuple[str, str, str]:
    today = datetime.now(local_zone()).date()
    return period_bounds(today, today)
