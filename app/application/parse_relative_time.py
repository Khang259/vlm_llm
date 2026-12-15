import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

WEEKDAY = {
    "thứ hai": 0,
    "thu hai": 0,
    "thứ 2": 0,
    "thứ ba": 1,
    "thu ba": 1,
    "thứ 3": 1,
    "thứ tư": 2,
    "thu tu": 2,
    "thứ 4": 2,
    "thứ năm": 3,
    "thu nam": 3,
    "thứ 5": 3,
    "thứ sáu": 4,
    "thu sau": 4,
    "thứ 6": 4,
    "thứ bảy": 5,
    "thu bay": 5,
    "thứ 7": 5,
    "chủ nhật": 6,
    "chu nhat": 6,
}


def parse_relative_time(text: str, tz_name: str) -> datetime | None:
    zone = ZoneInfo(tz_name)
    now = datetime.now(zone)
    lowered = text.lower().strip()
    hour, minute = _extract_clock(lowered)
    base: datetime | None = None

    if re.search(r"\bhôm nay\b|\bhom nay\b", lowered):
        base = now
    elif re.search(r"\bngày mai\b|\bmai\b|\bngay mai\b", lowered):
        base = now + timedelta(days=1)
    elif re.search(r"\btuần sau\b|\btuan sau\b", lowered):
        base = now + timedelta(days=7)
    else:
        for label, weekday in WEEKDAY.items():
            if label in lowered:
                base = _next_weekday(now, weekday)
                break

    absolute = _extract_absolute_date(lowered, zone)
    if absolute is not None:
        base = absolute

    if base is None:
        return None

    if hour is None:
        hour, minute = 9, 0
    return base.replace(hour=hour, minute=minute, second=0, microsecond=0)


def _extract_clock(text: str) -> tuple[int | None, int]:
    match = re.search(r"(\d{1,2})\s*(?:h|:)\s*(\d{0,2})", text)
    if not match:
        match = re.search(r"lúc\s+(\d{1,2})", text)
        if not match:
            return None, 0
        return int(match.group(1)), 0
    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    if hour > 23 or minute > 59:
        return None, 0
    return hour, minute


def _extract_absolute_date(text: str, zone: ZoneInfo) -> datetime | None:
    match = re.search(r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", text)
    if not match:
        return None
    day = int(match.group(1))
    month = int(match.group(2))
    year = int(match.group(3) or datetime.now(zone).year)
    try:
        return datetime(year, month, day, tzinfo=zone)
    except ValueError:
        return None


def _next_weekday(now: datetime, weekday: int) -> datetime:
    delta = (weekday - now.weekday()) % 7
    if delta == 0:
        delta = 7
    return now + timedelta(days=delta)
