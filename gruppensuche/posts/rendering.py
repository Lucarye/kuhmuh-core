from __future__ import annotations

from collections.abc import Sequence

import discord

from ..core.roster import _volunteer_ids, is_full
from ..games import game_for


def build_public_embed(guild: discord.Guild, data: dict) -> discord.Embed:
    game = game_for(data)
    if game is None:
        raise LookupError("Das Spiel für diesen Post ist nicht verfügbar.")
    rules = game.rules

    def member(uid: int, prefix: str) -> str:
        user = guild.get_member(uid)
        mention = user.mention if user else f"<@{uid}>"
        return rules.member(data, uid, mention, prefix)

    def section(label: str, ids: Sequence[int | str], prefix: str = "reservist") -> str:
        lines = "\n".join(f"• {member(int(uid), prefix)}" for uid in ids)
        return f"**{label}**\n{lines or '—'}"

    owner = member(int(data.get("owner_id", 0)), "owner")
    title, details = rules.header(data, owner)
    closed = data.get("is_closed")
    status = "🔴 Geschlossen" if closed else "🔴 Voll" if is_full(data) else "🟢 Offen"
    participants = data.get("participants") or []
    queue = data.get("auto_queue") or []
    capacity = int(data.get("max_players", 2))
    blocks = [
        f"**Status**\n{status}",
        section(f"Teilnehmer ({len(participants)}/{capacity})", participants, "participant"),
    ]
    if queue or not rules.manual_reserve:
        blocks.append(section(f"Warteliste · automatisches Nachrücken ({len(queue)})", queue))
    if rules.manual_reserve:
        volunteers = _volunteer_ids(data)
        blocks.append(section(f"Freiwillige Reservisten ({len(volunteers)})", volunteers))

    description = details + "\n\n".join(blocks)
    if len(description) > 4096:
        description = description[:4070].rsplit("\n", 1)[0] + "\n… (gekürzt)"
    embed = discord.Embed(title=title, description=description, timestamp=discord.utils.utcnow())
    if not closed:
        embed.set_footer(text=rules.hint)
    return embed
