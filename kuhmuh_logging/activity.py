from __future__ import annotations

import datetime as dt

from dateutil import tz

BERLIN = tz.gettz("Europe/Berlin")
if BERLIN is None:
    raise RuntimeError("Die Zeitzone Europe/Berlin ist nicht verfügbar.")

ANCHOR = dt.datetime(2026, 12, 6, 23, 59, tzinfo=BERLIN)
PERIOD = dt.timedelta(days=14)
TRACKED_ROLE_IDS = frozenset(
    {
        1507736702850961438,
        1507737469389635716,
        1507766101465891037,
        1198652039312453723,
        1198651655005159457,
        1204073376071548971,
        1198651056461189220,
        1198654286582788126,
        1507736781154549891,
    }
)
ACTIVITY_TYPES = ("messages", "reactions", "voice")


def period_start(now: dt.datetime) -> dt.datetime:
    if now.tzinfo is None:
        raise ValueError("Der Zeitpunkt muss eine Zeitzone enthalten.")
    local = now.astimezone(BERLIN)
    elapsed = local.replace(tzinfo=None) - ANCHOR.replace(tzinfo=None)
    return ANCHOR + (elapsed // PERIOD) * PERIOD


def period_key(start: dt.datetime) -> str:
    return start.date().isoformat()


def prune_activity(activity: dict, now: dt.datetime) -> None:
    start = period_start(now)
    keep = {period_key(start), period_key(start - PERIOD)}
    periods = activity.setdefault("periods", {})
    for key in list(periods):
        if key not in keep:
            del periods[key]


def increment_activity(
    activity: dict, member_id: int, kind: str, now: dt.datetime
) -> None:
    if kind not in ACTIVITY_TYPES:
        raise ValueError(f"Unbekannter Aktivitätstyp: {kind}")
    start = period_start(now)
    current_key = period_key(start)
    prune_activity(activity, now)
    periods = activity.setdefault("periods", {})
    counters = periods.setdefault(current_key, {}).setdefault(str(member_id), {})
    counters[kind] = counters.get(kind, 0) + 1
