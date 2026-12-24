from __future__ import annotations

import datetime as dt
from typing import ClassVar

from ...core.roster import _reservist_map
from ...core.timing import _format_day, _now_local
from ..rules import GameRules, RegistrationError
from .altar import _altar_ap_warning_for_target, _fmt_player_with_ap_stage_and_egg
from .categories import CATEGORIES
from .helpers import (
    _category_emoji,
    _fmt_player_with_ap,
    _fmt_player_with_ap_and_egg,
    _parse_int_strict,
    _sync_easter_egg_text,
)
from .rendering import change_label, post_details, post_title
from .settings import MEMBER_FIELDS
from .views import BdoPostView


class BdoRules(GameRules):
    view = BdoPostView
    legacy_categories = tuple(CATEGORIES)
    member_fields = MEMBER_FIELDS
    manual_reserve = True
    allow_ping = True
    delete_when_closed = False
    hint = "„Ich bin dabei“ bei voller Gruppe = automatisches Nachrücken. „Reservist“ = manuell."
    change_icons: ClassVar[dict[str, str]] = {
        "Gewünschte AP": "⚔️",
        "Host AP": "💪",
        "Run": "🏛️",
        "Menge": "📜",
    }

    def validate(self, action: str, values: dict) -> None:
        if action in ("join", "join_reserve", "adjust"):
            number = _parse_int_strict(values.get("ap"), allow_negative=True)
            if number is None:
                raise RegistrationError("Bitte nur Zahlen bei AP eintragen (z.B. 301).")
            values["ap"] = str(number)

    def update_member(self, data: dict, uid: int, prefix: str, values: dict) -> str | None:
        ap = values.get("ap")
        stage = values.get("stage")
        if ap is not None:
            data.setdefault(prefix + "_ap", {})[str(uid)] = ap
            if data.get("owner_id") == uid:
                data["owner_ap"] = ap
            _sync_easter_egg_text(data, uid, ap)
        if data.get("category") == "altar":
            if stage is not None:
                data.setdefault(prefix + "_altar_stage", {})[str(uid)] = stage
                if data.get("owner_id") == uid:
                    data["altar_cleared_step"] = stage
            if ap is not None:
                return _altar_ap_warning_for_target(data.get("altar_target_step"), ap)
        return None

    def remove_member(self, data: dict, uid: int) -> None:
        (data.get("easter_egg_texts") or {}).pop(str(uid), None)

    def member(self, data: dict, uid: int, mention: str, prefix: str) -> str:
        key = str(uid)
        if prefix == "owner":
            ap = data.get("owner_ap")
            stage = data.get("altar_cleared_step")
        elif prefix == "reservist":
            ap = _reservist_map(data, "reservist_ap", "waitlist_ap").get(key)
            stage = _reservist_map(data, "reservist_altar_stage", "waitlist_altar_stage").get(key)
        else:
            ap = (data.get("participant_ap") or {}).get(key)
            stage = (data.get("participant_altar_stage") or {}).get(key)
        eggs = data.get("easter_egg_texts")
        egg = str(eggs.get(key) or "").strip() if isinstance(eggs, dict) else None
        if data.get("category") == "altar":
            return _fmt_player_with_ap_stage_and_egg(mention, ap, stage, egg)
        if prefix == "owner":
            return _fmt_player_with_ap(mention, ap)
        return _fmt_player_with_ap_and_egg(mention, ap, egg)

    def header(self, data: dict, owner: str) -> tuple[str, str]:
        cat = str(data.get("category", "")).lower()
        details = post_details(data, cat, owner, int(data.get("max_players", 2)))
        day = data.get("day_date_iso") or _now_local().date().isoformat()
        try:
            day = _format_day(dt.date.fromisoformat(day))
        except (TypeError, ValueError):
            day = str(day)
        details += f"**Tag:** {day}\n**Start:** {data.get('start_text') or '—'}\n"
        if cat != "altar":
            details += f"**Geplante Dauer:** {data.get('duration_text') or '—'}\n"
        details += f"\n**Notiz:** {data.get('notes') or '—'}\n\n"
        return post_title(data, cat), details

    def change_title(self, data: dict) -> tuple[str, str]:
        return _category_emoji(data), change_label(data)
