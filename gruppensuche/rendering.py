from __future__ import annotations

import datetime as dt
from collections.abc import Sequence

import discord

from .core.roster import _reservist_ids, _reservist_map
from .core.timing import _format_day, _now_local
from .games.bdo.altar import (
    _fmt_player_with_ap_stage_and_egg,
)
from .games.bdo.helpers import (
    _fmt_player_with_ap,
    _fmt_player_with_ap_and_egg,
)
from .games.bdo.rendering import post_details, post_title


def build_public_embed(guild: discord.Guild, data: dict) -> discord.Embed:
    cat = str(data.get("category", "")).lower()
    owner_id = int(data.get("owner_id", 0))
    owner = guild.get_member(owner_id)

    day_iso = data.get("day_date_iso") or _now_local().date().isoformat()
    try:
        day_d = dt.date.fromisoformat(day_iso)
        day_str = _format_day(day_d)
    except (TypeError, ValueError):
        day_str = str(day_iso)

    max_players = int(data.get("max_players", 2))
    participants: list[int] = list(data.get("participants") or [])
    reservists = _reservist_ids(data)

    is_closed = bool(data.get("is_closed", False))
    is_full = len(participants) >= max_players

    status_line = "🔴 Geschlossen" if is_closed else "🔴 Voll" if is_full else "🟢 Offen"

    duration_text = data.get("duration_text") or "—"
    start_text = data.get("start_text") or "—"
    notes = data.get("notes") or "—"

    times_block = (
        f"**Tag:** {day_str}\n**Start:** {start_text}\n**Geplante Dauer:** {duration_text}\n\n"
    )
    notes_block = f"**Notiz:** {notes}\n\n"

    egg_map = data.get("easter_egg_texts")
    if not isinstance(egg_map, dict):
        egg_map = {}

    def _egg_for(uid: int) -> str | None:
        txt = str(egg_map.get(str(uid)) or "").strip()
        return txt or None

    def _build_user_lines(
        user_ids: Sequence[int | str], ap_dict: dict, stage_dict: dict | None = None
    ) -> list[str]:
        lines_out: list[str] = []
        use_altar = cat == "altar"

        for uid in user_ids:
            uid_int = int(uid)
            m = guild.get_member(uid_int)
            mention = m.mention if m else f"<@{uid_int}>"
            ap = ap_dict.get(str(uid_int))

            if use_altar:
                raw_stage = None
                if isinstance(stage_dict, dict):
                    raw_stage = stage_dict.get(str(uid_int))
                lines_out.append(
                    _fmt_player_with_ap_stage_and_egg(
                        mention,
                        ap,
                        raw_stage,
                        _egg_for(uid_int),
                    )
                )
            else:
                lines_out.append(_fmt_player_with_ap_and_egg(mention, ap, _egg_for(uid_int)))
        return lines_out

    owner_txt = owner.mention if owner else f"<@{owner_id}>"
    owner_ap = data.get("owner_ap")
    owner_display = _fmt_player_with_ap(owner_txt, owner_ap)
    if cat == "altar":
        owner_display = _fmt_player_with_ap_stage_and_egg(
            owner_txt, owner_ap, data.get("altar_cleared_step"), _egg_for(owner_id)
        )
        times_block = f"**Tag:** {day_str}\n**Start:** {start_text}\n\n"

    status_block = f"**Status**\n{status_line}\n\n"

    part_lines = _build_user_lines(
        participants,
        data.get("participant_ap") or {},
        data.get("participant_altar_stage") or {},
    )
    participants_block = (
        f"**Teilnehmer ({len(participants)}/{max_players})**\n"
        + ("\n".join([f"• {x}" for x in part_lines]) if part_lines else "—")
        + "\n\n"
    )

    reservist_lines = _build_user_lines(
        reservists,
        _reservist_map(data, "reservist_ap", "waitlist_ap"),
        _reservist_map(data, "reservist_altar_stage", "waitlist_altar_stage"),
    )
    wait_block = f"**Reservisten ({len(reservists)})**\n" + (
        "\n".join([f"• {x}" for x in reservist_lines]) if reservist_lines else "—"
    )

    description = (
        post_details(data, cat, owner_display, max_players)
        + times_block
        + notes_block
        + status_block
        + participants_block
        + wait_block
    )
    if len(description) > 4096:
        description = description[:4070].rsplit("\n", 1)[0] + "\n… (gekürzt)"
    embed = discord.Embed(
        title=post_title(data, cat), description=description, timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text="Klicke auf „Ich bin dabei“, um dich einzutragen.")
    return embed
