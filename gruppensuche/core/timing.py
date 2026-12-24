from __future__ import annotations

import datetime as dt
import re
from zoneinfo import ZoneInfo

from ..settings import FEATURE_AUTO_CLOSE, FEATURE_DM_REMINDERS

WEEKDAYS_DE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


BERLIN = ZoneInfo("Europe/Berlin")


def _now_local() -> dt.datetime:
    return dt.datetime.now(BERLIN)


def _format_day(d: dt.date) -> str:
    wd = WEEKDAYS_DE[d.weekday()]
    return f"{wd}, {d.day:02d}.{d.month:02d}."


_TIME_RE = re.compile(r"(?P<h>\d{1,2})(?:[:\.,](?P<m>\d{2}))?\s*(?:uhr)?", re.IGNORECASE)


_REL_TIME_RE = re.compile(
    r"\bin\s*(?P<n>\d{1,4})\s*(?P<unit>h|std|stunde|stunden|m|min|mins|minute|minuten)\b",
    re.IGNORECASE,
)


def _parse_time_token(token: str) -> tuple[int, int] | None:
    token = (token or "").strip().lower()
    m = _TIME_RE.search(token)
    if not m:
        return None
    h = int(m.group("h"))
    mi = int(m.group("m") or 0)
    if h == 24 and mi == 0:
        return (24, 0)
    if h < 0 or h > 23 or mi < 0 or mi > 59:
        return None
    return (h, mi)


def _extract_start_time_from_start_text(start_text: str) -> tuple[int, int] | None:
    """
    Extrahiert eine HH:MM (lokal) aus freiem Text.
    Relative Angaben ("in 3h") werden hier NICHT verarbeitet – das macht _extract_start_dt_from_start_text().
    """
    t = (start_text or "").strip().lower()
    if not t:
        return None

    if "zwischen" in t and "und" in t:
        parts = t.replace("zwischen", "").split("und")
        if len(parts) >= 2:
            p1 = _parse_time_token(parts[0])
            return p1

    if "-" in t:
        left = t.split("-", 1)[0]
        p1 = _parse_time_token(left)
        return p1

    return _parse_time_token(t)


def _extract_start_dt_from_start_text(
    day_d: dt.date, start_text: str, reference: dt.datetime
) -> dt.datetime | None:
    """
    Liefert ein konkretes start_dt (Europe/Berlin), wenn parsebar.
    Unterstützt zusätzlich:
      - "in 3h", "in 45m", "in 2 std", "in 30 min"
    ABER nur, wenn day_d == heute (sonst wird's semantisch komisch).
    """
    t = (start_text or "").strip().lower()
    if not t:
        return None

    # Relative Zeiten beziehen sich auf Erstellung bzw. letzte Terminänderung.
    if "jetzt" in t or "sofort" in t:
        return dt.datetime.combine(day_d, dt.time(reference.hour, reference.minute), tzinfo=BERLIN)
    today = reference.date()

    m = _REL_TIME_RE.search(t)
    if m:
        if day_d != today:
            return None

        n = int(m.group("n"))
        unit = (m.group("unit") or "").lower()

        now = reference
        if unit in ("h", "std", "stunde", "stunden"):
            return (now + dt.timedelta(hours=n)).replace(second=0, microsecond=0)
        if unit in ("m", "min", "mins", "minute", "minuten"):
            return (now + dt.timedelta(minutes=n)).replace(second=0, microsecond=0)

        return None

    hm = _extract_start_time_from_start_text(start_text)
    if not hm:
        return None

    h, m2 = hm
    tz = BERLIN

    if h == 24 and m2 == 0:
        return dt.datetime.combine(
            day_d + dt.timedelta(days=1),
            dt.time(0, 0),
            tzinfo=tz,
        )

    return dt.datetime.combine(
        day_d,
        dt.time(h, m2),
        tzinfo=tz,
    )


def _build_start_dt_if_possible(data: dict) -> dt.datetime | None:
    day_iso = str(data.get("day_date_iso") or "").strip()
    if not day_iso:
        return None
    try:
        day_d = dt.date.fromisoformat(day_iso)
    except (TypeError, ValueError):
        return None

    start_text = str(data.get("start_text") or "")
    stamp = data.get("start_reference") or data.get("created_at")
    reference = dt.datetime.fromtimestamp(stamp, BERLIN) if stamp else _now_local()
    return _extract_start_dt_from_start_text(day_d, start_text, reference)


def _end_of_day_2359(day_d: dt.date) -> dt.datetime:
    """
    23:59 lokal (Europe/Berlin). Absichtlich ohne Sekunden.
    Beispiel: 15.02 23:59:59 -> Basis wird 15.02 23:59.
    """
    return dt.datetime.combine(day_d, dt.time(23, 59), tzinfo=BERLIN)


def _build_auto_close_dt(data: dict) -> dt.datetime | None:
    """
    Auto-Close Regel:
    - wenn start_dt parsebar: start_dt + 24h
    - sonst: (day_d 23:59) + 24h
    """
    day_iso = str(data.get("day_date_iso") or "").strip()
    if not day_iso:
        return None
    try:
        day_d = dt.date.fromisoformat(day_iso)
    except (TypeError, ValueError):
        return None

    start_dt = _build_start_dt_if_possible(data)
    base = start_dt if start_dt else _end_of_day_2359(day_d)

    return base + dt.timedelta(hours=24)


def due_action(post: dict, now: dt.datetime) -> str | None:
    if post.get("is_closed"):
        return None
    if FEATURE_AUTO_CLOSE and not post.get("auto_closed_at"):
        close = _build_auto_close_dt(post)
        if close and now >= close:
            return "close"
    if FEATURE_DM_REMINDERS and not (post.get("reminders") or {}).get("start_30m"):
        start = _build_start_dt_if_possible(post)
        if start and start - dt.timedelta(minutes=30) <= now < start:
            return "remind"
    return None


def _fmt_number(val: int | str | None) -> str:
    if val is None:
        return "—"

    try:
        n = int(val)
        return f"{n:,}".replace(",", ".")
    except (ValueError, TypeError):
        return str(val)


def _format_remaining(seconds: int) -> str:
    direction = "in" if seconds > 0 else "vor"
    days, rem = divmod(abs(seconds), 86400)
    hours, rem = divmod(rem, 3600)
    minutes, sec = divmod(rem, 60)
    if days:
        return f"{direction} 1 Tag" if days == 1 else f"{direction} {days} Tagen"
    if hours:
        return f"{direction} {hours}h {minutes:02d}m"
    if minutes:
        return f"{direction} {minutes}m {sec:02d}s"
    return f"{direction} {sec}s"
