"""Belegung und Nachrücken für alle Vorlagen, unabhängig von Discord und Red."""

from enum import Enum, auto


class Position(Enum):
    ACTIVE = auto()
    WAITING = auto()
    VOLUNTEER = auto()


def position(data: dict, uid: int) -> Position | None:
    if uid in (data.get("participants") or []):
        return Position.ACTIVE
    if uid in (data.get("reservists") or []):
        if uid in (data.get("auto_queue") or []):
            return Position.WAITING
        return Position.VOLUNTEER
    return None


def is_full(data: dict) -> bool:
    return len(data.get("participants") or []) >= int(data.get("max_players", 2))


def place(data: dict, uid: int, target: Position | None, fields: tuple[str, ...]) -> None:
    # Beide Reservearten nutzen die bisherigen Wertefelder. Nur auto_queue bestimmt die Reihenfolge.
    lists = {
        "participants": target == Position.ACTIVE,
        "reservists": target in (Position.VOLUNTEER, Position.WAITING),
        "auto_queue": target == Position.WAITING,
    }
    for key, wanted in lists.items():
        users = data.setdefault(key, [])
        if wanted and uid not in users:
            users.append(uid)
        elif not wanted and uid in users:
            users.remove(uid)

    if target is None:
        for prefix in ("participant", "reservist"):
            for suffix in fields:
                (data.get(prefix + "_" + suffix) or {}).pop(str(uid), None)
        return

    source, dest = (
        ("reservist", "participant") if target == Position.ACTIVE else ("participant", "reservist")
    )
    for suffix in fields:
        value = (data.get(source + "_" + suffix) or {}).pop(str(uid), None)
        if value is not None:
            data.setdefault(dest + "_" + suffix, {})[str(uid)] = value


def fill_vacancies(data: dict, fields: tuple[str, ...]) -> None:
    if data.get("is_closed"):
        return
    queue = data.get("auto_queue") or []
    while queue and not is_full(data):
        uid = queue.pop(0)
        if uid in (data.get("reservists") or []) and uid not in (data.get("participants") or []):
            place(data, uid, Position.ACTIVE, fields)


def _reservist_ids(data: dict) -> list[int]:
    """Liest Reservisten; alte Warteschlangen-Daten bleiben lesbar."""
    raw = data.get("reservists")
    legacy = data.get("waitlist") or []
    if not isinstance(raw, list) or (not raw and legacy):
        raw = legacy
    return [int(uid) for uid in raw]


def _volunteer_ids(data: dict) -> list[int]:
    queued = {int(uid) for uid in data.get("auto_queue") or []}
    return [uid for uid in _reservist_ids(data) if uid not in queued]


def _reservist_map(data: dict, key: str, legacy_key: str) -> dict:
    current = data.get(key)
    legacy = data.get(legacy_key)
    if isinstance(current, dict) and (current or not isinstance(legacy, dict) or not legacy):
        return current
    return legacy if isinstance(legacy, dict) else {}
