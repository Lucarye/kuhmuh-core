from __future__ import annotations

import logging
import random

import discord

from .settings import (
    ADMIN_ROLE_ID,
    ATORAXXION_DUNGEONS,
    BOSSES,
    EASTER_EGG_AP,
    EASTER_EGG_TEXT_POOL,
    EDANIA_EMOJI,
    GYFIN_EMOJI,
    MIRUMOK_EMOJI,
    MUHKUH_EMOJI,
    NEGATIVE_EASTER_EGG_TEXT_POOL,
    OFFIZIER_ROLE_ID,
    OLUN_EMOJI,
    PILAFE_EMOJI,
    SPOTS,
)


def _olun_tier_label(tier: str) -> str:
    return {"normal": "Normal", "dehkia1": "Dehkia 1", "dehkia2": "Dehkia 2"}.get(tier, tier)


def _parse_int_strict(val: object, *, allow_negative: bool = False) -> int | None:
    """
    Erlaubt nur Ziffern + gängige Trenner (., , und Leerzeichen).
    Mit allow_negative=True ist zusätzlich ein führendes Minus erlaubt.
    - "3245" -> 3245
    - "3.245" / "3,245" / "3 245" -> 3245
    Alles andere (Buchstaben etc.) -> None
    """
    s = str(val or "").strip()
    if not s:
        return None

    sign = -1 if allow_negative and s.startswith("-") else 1
    if sign < 0:
        s = s[1:].strip()
        if not s:
            return None

    allowed = set("0123456789., ")
    if any(ch not in allowed for ch in s):
        return None

    digits = "".join(ch for ch in s if ch.isdigit())
    if not digits:
        return None

    try:
        return sign * int(digits)
    except (TypeError, ValueError):
        return None


def _member_from_interaction(interaction: discord.Interaction) -> discord.Member | None:
    if isinstance(interaction.user, discord.Member):
        return interaction.user
    if interaction.guild:
        return interaction.guild.get_member(interaction.user.id)
    return None


def _category_emoji(data: dict) -> str:
    cat = str(data.get("category") or "").lower()
    spot = str(data.get("spot_key") or "").lower()

    if cat == "muhhelfer":
        return MUHKUH_EMOJI

    if cat == "pilafe":
        return PILAFE_EMOJI

    if cat == "atoraxxion":
        return "🏛️"

    if cat == "altar":
        return "🩸"

    if cat == "spots":
        if spot == "mirumok":
            return MIRUMOK_EMOJI
        if spot == "gyfin":
            return GYFIN_EMOJI
        if spot == "olun":
            return OLUN_EMOJI
        if spot == "edania":
            return EDANIA_EMOJI

    return MUHKUH_EMOJI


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


def _party_size_help_text(min_n: int, max_n: int) -> str:
    return (
        f"Wähle die maximale Teilnehmerzahl **{min_n}–{max_n}** (inkl. dir).\n"
        f"Beispiel: **{max_n}** = du + **{max_n - 1}** weitere."
    )


def _fmt_thousands_de(val: object) -> str:
    """
    Formatiert Integers wie 4000 -> '4.000'
    Wenn nicht eindeutig int: gibt original als String zurück.
    """
    s = str(val or "").strip()
    if not s:
        return "—"

    plus = s.endswith("+")
    core = s[:-1] if plus else s

    sign = ""
    if core.startswith("-"):
        sign = "-"
        core = core[1:]

    if core.isdigit():
        n = int(core)
        out = f"{n:,}".replace(",", ".")
        return sign + out + ("+" if plus else "")

    return s


def _ap_triggers_easter_egg(ap_val: str | None) -> bool:
    """Trigger: AP > 432 oder jeder negative AP-Wert."""
    n = _parse_int_strict(ap_val, allow_negative=True)
    if n is None:
        return False
    return n < 0 or n > EASTER_EGG_AP


def _easter_egg_pool(ap_val: str | None) -> list[str]:
    n = _parse_int_strict(ap_val, allow_negative=True)
    if n is not None and n < 0:
        return NEGATIVE_EASTER_EGG_TEXT_POOL
    return EASTER_EGG_TEXT_POOL


def _ensure_easter_egg_text(data: dict, user_id: int, ap_val: str | None) -> str | None:
    """
    Würfelt EINMALIG einen Text, wenn AP triggern.
    Speichert pro Post pro User in data['easter_egg_texts'].
    """
    if not _ap_triggers_easter_egg(ap_val):
        return None

    egg_map = data.get("easter_egg_texts")
    if not isinstance(egg_map, dict):
        egg_map = {}

    key = str(user_id)
    pool = _easter_egg_pool(ap_val)
    if key in egg_map and str(egg_map[key]).strip() in pool:
        return str(egg_map[key])

    txt = random.choice(pool) if pool else "✨"
    egg_map[key] = txt
    data["easter_egg_texts"] = egg_map
    return txt


def _sync_easter_egg_text(data: dict, user_id: int, ap_val: str | None) -> str | None:
    """
    Stellt sicher:
    - AP triggert -> Text existiert (einmalig würfeln)
    - AP triggert NICHT -> Text wird entfernt (falls vorhanden)
    """
    egg_map = data.get("easter_egg_texts")
    if not isinstance(egg_map, dict):
        egg_map = {}

    key = str(user_id)

    if _ap_triggers_easter_egg(ap_val):
        pool = _easter_egg_pool(ap_val)
        if key in egg_map and str(egg_map.get(key) or "").strip() in pool:
            return str(egg_map[key])
        txt = random.choice(pool) if pool else "✨"
        egg_map[key] = txt
        data["easter_egg_texts"] = egg_map
        return txt

    if key in egg_map:
        egg_map.pop(key, None)
        data["easter_egg_texts"] = egg_map
    return None


def _fmt_player_with_ap_and_egg(mention: str, ap_val: str | None, egg_text: str | None) -> str:
    ap_disp = _fmt_thousands_de(ap_val) if ap_val else None
    base = f"{mention} ({ap_disp} AP)" if ap_disp else mention
    if egg_text:
        return f"{base} ✨ {egg_text}"
    return base


def _fmt_player_with_ap(mention: str, ap_val: str | None) -> str:
    ap_disp = _fmt_thousands_de(ap_val) if ap_val else None
    return f"{mention} ({ap_disp} AP)" if ap_disp else mention


def _has_mod_rights(member: discord.Member) -> bool:
    role_ids = {r.id for r in member.roles}
    if ADMIN_ROLE_ID and ADMIN_ROLE_ID in role_ids:
        return True
    return bool(OFFIZIER_ROLE_ID and OFFIZIER_ROLE_ID in role_ids)


def _is_admin_only(member: discord.Member) -> bool:
    if not ADMIN_ROLE_ID:
        return False
    return ADMIN_ROLE_ID in {r.id for r in member.roles}


def _boss_name(key: str) -> str:
    for k, name in BOSSES:
        if k == key:
            return name
    return key


def _spot_name(key: str) -> str:
    for k, name in SPOTS:
        if k == key:
            return name
    return key


def _sum_runs(boss_runs: dict[str, int]) -> int:
    return sum(boss_runs.values())


def _reservist_ids(data: dict) -> list[int]:
    """Liest Reservisten; alte Warteschlangen-Daten bleiben lesbar."""
    raw = data.get("reservists")
    legacy = data.get("waitlist") or []
    if not isinstance(raw, list) or (not raw and legacy):
        raw = legacy
    return [int(uid) for uid in raw]


def _reservist_map(data: dict, key: str, legacy_key: str) -> dict:
    current = data.get(key)
    legacy = data.get(legacy_key)
    if isinstance(current, dict) and (current or not isinstance(legacy, dict) or not legacy):
        return current
    return legacy if isinstance(legacy, dict) else {}


def _normalize_atoraxxion_runs(data: dict) -> list[str]:
    """
    Normalisiert die Atoraxxion-Auswahl zu Keys:
    vahmalkea / sycrakea / yolunakea / orzekea

    Unterstützt:
    - neue Form:  atoraxxion_runs: list[str]
    - legacy:     atoraxxion_run: str
    - legacy:     "full" => kompletter Run
    """
    raw = data.get("atoraxxion_runs") or data.get("atoraxxion_run")
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, (list, set, tuple)):
        return []
    keys = {str(value).strip().lower() for value in raw}
    full = bool(keys.intersection({"complete_run", "full", "komplett", "complete", "all"}))
    return [key for key, _ in ATORAXXION_DUNGEONS if full or key in keys]


log = logging.getLogger("red.kuhmuh.gruppensuche")
