from __future__ import annotations

import datetime as dt
from collections.abc import Sequence

import discord

from .altar import (
    _altar_current_start_stage,
    _altar_estimated_duration_minutes,
    _altar_selected_ap_lines,
    _fmt_altar_stage,
    _fmt_duration_minutes,
    _fmt_player_with_ap_stage_and_egg,
)
from .core.roster import _reservist_ids, _reservist_map
from .core.timing import _format_day, _now_local
from .helpers import (
    _boss_name,
    _fmt_player_with_ap,
    _fmt_player_with_ap_and_egg,
    _fmt_thousands_de,
    _normalize_atoraxxion_runs,
    _olun_tier_label,
    _spot_name,
)
from .settings import (
    AKVK_NORMAL,
    AKVK_SCHWER,
    ATORAXXION_DUNGEONS,
    CHEER_EMOJI,
    EDANIA_EMOJI,
    GYFIN_EMOJI,
    MIRUMOK_EMOJI,
    MUHKUH_EMOJI,
    OLUN_EMOJI,
    OLUN_REQ,
    OLUN_TOTAL_AP,
    PILAFE_EMOJI,
    SPOT_REQ,
    SPOT_TOTAL_AP,
)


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
        _details(data, cat, owner_display, max_players)
        + times_block
        + notes_block
        + status_block
        + participants_block
        + wait_block
    )
    if len(description) > 4096:
        description = description[:4070].rsplit("\n", 1)[0] + "\n… (gekürzt)"
    embed = discord.Embed(
        title=_title(data, cat), description=description, timestamp=discord.utils.utcnow()
    )
    embed.set_footer(text="Klicke auf „Ich bin dabei“, um dich einzutragen.")
    return embed


def _title(data: dict, cat: str) -> str:
    if cat == "muhhelfer":
        diff = str(data.get("difficulty", "normal")).lower()
        diff_label = "Schwer" if diff == "schwer" else "Normal"
        title = f"{MUHKUH_EMOJI} Gruppensuche – Muhhelfer ({diff_label})"
    elif cat == "spots":
        spot = str(data.get("spot_key", ""))
        if spot == "olun":
            tier = str(data.get("olun_tier", "normal"))
            tier_label = _olun_tier_label(tier)
            title = f"{OLUN_EMOJI} Gruppensuche – Olun ({tier_label})"
        else:
            if spot == "mirumok":
                emoji = MIRUMOK_EMOJI
            elif spot == "gyfin":
                emoji = GYFIN_EMOJI
            elif spot == "olun":
                emoji = OLUN_EMOJI
            elif spot == "edania":
                emoji = EDANIA_EMOJI
            else:
                emoji = CHEER_EMOJI
            title = f"{emoji} Gruppensuche – {_spot_name(spot)}"
    else:
        if cat == "altar":
            title = "🩸 Gruppensuche – Altar des Blutes"
        elif cat == "atoraxxion":
            title = "🏛️ Gruppensuche – Atoraxxion"
        else:
            title = f"{PILAFE_EMOJI} Gruppensuche – Pila Fe"

    return title


def _details(data: dict, cat: str, owner_display: str, max_players: int) -> str:
    req_text = data.get("req_text") or ""

    if cat == "muhhelfer":
        diff = str(data.get("difficulty", "normal")).lower()
        diff_label = "Schwer" if diff == "schwer" else "Normal"
        diff_icon = "🔴" if diff == "schwer" else "🟢"
        req_default = AKVK_SCHWER if diff == "schwer" else AKVK_NORMAL
        req = req_text or req_default

        header = (
            f"**Suchender:** {owner_display}\n"
            f"**Kategorie:** Muhhelfer (LoML Bosse)\n"
            f"**Schwierigkeit:** {diff_icon} {diff_label}\n"
            f"**Anforderung AK/VK:** {req}\n"
            f"**Max. Teilnehmer:** {max_players}\n\n"
        )

        boss_runs = data.get("boss_runs") or {}
        boss_lines = []
        has_double = False
        for key, runs in boss_runs.items():
            name = _boss_name(str(key))
            if int(runs) >= 2:
                has_double = True
                boss_lines.append(f"• {name} **(Doppel Run)**")
            else:
                boss_lines.append(f"• {name}")

        bosses_block = "**Bosse:**\n" + ("\n".join(boss_lines) if boss_lines else "—") + "\n\n"
        if has_double:
            bosses_block += "⚠️ **2. Charakter erforderlich**\n\n"

        return header + bosses_block

    elif cat == "spots":
        spot = str(data.get("spot_key", ""))
        if spot == "olun":
            tier = str(data.get("olun_tier", "normal")).lower()
            req_default = OLUN_REQ.get(tier, "")
        else:
            req_default = SPOT_REQ.get(spot, "")
        req = req_text or req_default

        header = (
            f"**Suchender:** {owner_display}\n"
            f"**Kategorie:** Gruppenspots\n"
            f"**Anforderung AK/VK:** {req if req else '—'}\n"
            f"**Max. Teilnehmer:** {max_players}\n\n"
        )

        spot_block = ""
        if spot == "olun":
            tier = str(data.get("olun_tier", "normal")).lower()
            tier_label = _olun_tier_label(tier)
            spot_block += (
                f"**Spot:** Olun\n**Stufe:** {tier_label}\n{OLUN_TOTAL_AP.get(tier, '')}\n\n"
            )
        else:
            total_ap = SPOT_TOTAL_AP.get(spot, "")
            if total_ap:
                spot_block += f"**Spot:** {_spot_name(spot)}\n{total_ap}\n\n"
            else:
                spot_block += f"**Spot:** {_spot_name(spot)}\n\n"

        return header + spot_block

    elif cat == "altar":
        req_text = data.get("req_text") or ""
        req_line = f"**Gewünschte AP:** {req_text}\n" if req_text else "**Gewünschte AP:** —\n"

        target = data.get("altar_target_step")
        target_txt = _fmt_altar_stage(target)

        start_stage = _altar_current_start_stage(data)
        start_stage_txt = _fmt_altar_stage(start_stage)

        duration_minutes = _altar_estimated_duration_minutes(data)
        duration_calc_txt = (
            _fmt_duration_minutes(duration_minutes) if duration_minutes is not None else "—"
        )
        try:
            target_stage_int = int(target) if target is not None else None
        except (TypeError, ValueError):
            target_stage_int = None
        if (
            duration_minutes is None
            and start_stage is not None
            and target_stage_int is not None
            and target_stage_int < start_stage
        ):
            duration_calc_txt = "Noch nicht berechenbar"

        current_group_size = len(list(data.get("participants") or []))
        duration_hint = (
            f"⚠️ Berechnung basiert auf aktueller Gruppenzusammensetzung ({current_group_size}/{max_players}).\n"
            "_Hinweis: Pro Stufe werden maximal 8 Minuten berechnet._\n\n"
        )

        selected_ap_lines = _altar_selected_ap_lines(
            start_step=start_stage,
            target_step=target,
        )
        recommended_lines = "\n".join(selected_ap_lines) if selected_ap_lines else "—"

        header = (
            f"**Suchender:** {owner_display}\n"
            f"**Kategorie:** Altar des Blutes\n"
            + req_line
            + f"**Max. Teilnehmer:** {max_players}\n\n"
        )

        altar_block = (
            f"**Fortschritt:**\n"
            f"• Niedrigste aktuelle Gruppen-Stufe: {start_stage_txt}\n"
            f"• Ziel-Stufe: {target_txt}\n"
            f"• Geschätzte Dauer: {duration_calc_txt}\n\n"
            + duration_hint
            + f"**Empfohlene Stufenwerte:**\n"
            f"{recommended_lines}\n\n"
        )

        return header + altar_block

    elif cat == "atoraxxion":
        runs = _normalize_atoraxxion_runs(data)

        req_text = data.get("req_text") or ""
        req_line = f"**Gewünschte AP:** {req_text}\n" if req_text else "**Gewünschte AP:** —\n"

        header = (
            f"**Suchender:** {owner_display}\n"
            f"**Kategorie:** Atoraxxion\n" + req_line + f"**Max. Teilnehmer:** {max_players}\n\n"
        )

        dungeon_map = dict(ATORAXXION_DUNGEONS)
        all_keys = set(dungeon_map)
        runs_ordered = runs

        if runs_ordered and set(runs_ordered) == all_keys:
            run_label = "Kompletter Run"
        elif runs_ordered:
            run_label = "Teil-Run"
        else:
            run_label = "—"

        run_count = len(runs_ordered)

        selection_block = f"**🏛️ Run:** {run_label} ({run_count}/4)\n\n"
        if runs_ordered:
            lines_sel = "\n".join([f"• **{dungeon_map[k]}**" for k in runs_ordered])
            selection_block += f"**Dungeons:**\n{lines_sel}\n\n"

        return header + selection_block

    else:
        amount = _fmt_thousands_de(data.get("scroll_amount"))
        header = (
            f"**Suchender:** {owner_display}\n"
            f"**Kategorie:** Pila Fe Schriftrollen\n"
            f"**Menge:** {amount}\n"
            f"**Max. Teilnehmer:** {max_players}\n\n"
        )

        return header
