from __future__ import annotations

import discord

from ...core.access import _is_admin_only
from ...core.timing import _now_local
from ...settings import MUHKUH_EMOJI
from .helpers import _spot_name, _sync_easter_egg_text
from .session import WizardSession
from .settings import (
    ACTIVE_SPOTS,
    AKVK_NORMAL,
    AKVK_SCHWER,
    CHEER_EMOJI,
    ENABLED_CATEGORIES,
    GAME_KEY,
    OLUN_REQ,
    PILAFE_EMOJI,
    ROLE_ALTAR_ID,
    ROLE_ATORAXXION_ID,
    ROLE_NORMAL_ID,
    ROLE_OLUN_DEHKIA1_ID,
    ROLE_OLUN_DEHKIA2_ID,
    ROLE_OLUN_NORMAL_ID,
    ROLE_PILAFE_ID,
    ROLE_SCHWER_ID,
    SPOT_PING_ROLE,
    SPOT_REQ,
)


def _allowed_party_range(category: str) -> tuple[int, int]:
    return 2, 3 if category in ("spots", "altar") else 5


def _default_req_for(data: dict) -> str:
    cat = data.get("category")
    if cat == "muhhelfer":
        diff = data.get("difficulty", "normal")
        return AKVK_SCHWER if diff == "schwer" else AKVK_NORMAL

    if cat == "spots":
        spot = data.get("spot_key", "")
        if spot == "olun":
            tier = str(data.get("olun_tier") or "normal").lower()
            return OLUN_REQ.get(tier, "")
        return SPOT_REQ.get(spot, "")

    return ""


CATEGORIES = {
    "muhhelfer": ("Muhhelfer (LoML Bosse)", MUHKUH_EMOJI),
    "spots": ("Gruppenspots (Mirumok / Gyfin / Olun / Edania)", CHEER_EMOJI),
    "pilafe": ("Pila Fe Schriftrollen", PILAFE_EMOJI),
    "altar": ("Altar des Blutes (Tower Defense)", "🩸"),
    "atoraxxion": ("Atoraxxion (Dungeon)", "🏛️"),
}

_FIXED_PINGS = {
    "pilafe": ("Pila Fe", ROLE_PILAFE_ID),
    "atoraxxion": ("Atoraxxion", ROLE_ATORAXXION_ID),
    "altar": ("Altar", ROLE_ALTAR_ID),
}
_OLUN_PINGS = {
    "normal": ("Olun Normal", ROLE_OLUN_NORMAL_ID),
    "dehkia1": ("Olun Dehkia1", ROLE_OLUN_DEHKIA1_ID),
    "dehkia2": ("Olun Dehkia2", ROLE_OLUN_DEHKIA2_ID),
}


def _ping_target(data: dict) -> tuple[str, int | None]:
    cat = str(data.get("category") or "").lower()
    if cat == "muhhelfer":
        return (
            ("Schwer", ROLE_SCHWER_ID)
            if data.get("difficulty") == "schwer"
            else ("Normal", ROLE_NORMAL_ID)
        )
    if cat == "spots":
        spot = str(data.get("spot_key") or "").lower()
        if spot == "olun":
            tier = str(data.get("olun_tier") or "").lower()
            return _OLUN_PINGS.get(tier, _OLUN_PINGS["normal"])
        return _spot_name(spot) if spot else "", SPOT_PING_ROLE.get(spot)
    return _FIXED_PINGS.get(cat, ("", None))


def ping_label(data: dict) -> str:
    name, _ = _ping_target(data)
    return f"Rollen-Ping ({name})" if name else "Rollen-Ping"


def build_draft(
    member: discord.Member, session: WizardSession, ping_role_override: int | None
) -> dict:
    cat = session.category or ""

    if not ENABLED_CATEGORIES.get(cat) or (cat == "spots" and session.spot_key not in ACTIVE_SPOTS):
        raise ValueError("❌ Diese Kategorie oder dieser Spot ist nicht verfügbar.")

    day_iso = session.day_date_iso or _now_local().date().isoformat()
    max_players = session.max_players or 0
    low, high = _allowed_party_range(cat)
    if not (1 if _is_admin_only(member) else low) <= max_players <= high:
        raise ValueError("❌ Ungültige Teilnehmerzahl.")
    owner_id = member.id

    data: dict = {
        "game_key": GAME_KEY,
        "category": session.category,
        "day_date_iso": day_iso,
        "max_players": max_players,
        "participants": [owner_id],
        "duration_text": session.duration_text,
        "start_text": session.start_text,
        "req_text": session.req_text,
        "notes": session.notes,
        "owner_ap": session.own_ap,
        "participant_ap": {str(owner_id): session.own_ap or ""},
        "reservist_ap": {},
        "participant_altar_stage": {str(owner_id): session.altar_cleared_step}
        if session.category == "altar" and session.altar_cleared_step is not None
        else {},
        "reservist_altar_stage": {},
        "atoraxxion_runs": list(session.atoraxxion_runs or []),
        "altar_cleared_step": session.altar_cleared_step,
        "altar_target_step": session.altar_target_step,
    }
    _sync_easter_egg_text(data, owner_id, session.own_ap)

    if session.category == "muhhelfer":
        data["difficulty"] = session.difficulty or "normal"
        data["boss_runs"] = dict(session.boss_runs)
    if session.category == "spots":
        data["spot_key"] = session.spot_key
        if (session.spot_key or "") == "olun":
            data["olun_tier"] = session.olun_tier or "normal"

    if session.category == "pilafe":
        data["scroll_amount"] = session.scroll_amount

    _, role = _ping_target(data)
    data["ping_role_id"] = ping_role_override or role
    if not data["ping_role_id"]:
        raise ValueError("❌ Für diese Vorlage fehlt die Ping-Rolle.")
    return data
