from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
from typing import TYPE_CHECKING

import discord

from .core import log
from .core.roster import _reservist_ids
from .core.timing import _fmt_number, _format_day, _format_remaining, _now_local, due_action
from .helpers import _category_emoji, _olun_tier_label, _spot_name
from .settings import (
    FEATURE_DM_REMINDERS,
    GUILD_ID,
    MUHKUH_EMOJI,
    PARTICIPANT_PING_COOLDOWN_SECONDS,
    PING_COOLDOWN_SECONDS,
)

if TYPE_CHECKING:
    from .base import SearchCog


class Notifications:
    def __init__(self, cog: SearchCog):
        self.cog = cog
        self._edit_notify_tasks: dict[int, asyncio.Task] = {}

    def member_has_no_dm_role(self, member: discord.Member) -> bool:
        return any(r.id == self.cog.no_dm_role_id for r in getattr(member, "roles", []))

    def collect_recipients(self, data: dict) -> list[int]:
        """Teilnehmer + Reservisten, ohne Owner, unique, stable order."""
        owner_id = int(data.get("owner_id", 0))
        participants = [int(x) for x in (data.get("participants") or [])]
        reservists = _reservist_ids(data)

        seen = set()
        out: list[int] = []
        for uid in participants + reservists:
            if uid == owner_id:
                continue
            if uid in seen:
                continue
            seen.add(uid)
            out.append(uid)
        return out

    def build_jump(self, guild: discord.Guild, data: dict) -> str:
        mid = int(data.get("message_id", 0))
        cid = int(data.get("channel_id", 0))
        return f"https://discord.com/channels/{guild.id}/{cid}/{mid}"

    def norm_text(self, v: object) -> str:
        s = str(v or "").strip()
        return s if s else "—"

    def truncate(self, s: str, n: int = 160) -> str:
        s = (s or "").strip()
        if len(s) <= n:
            return s
        return s[: n - 1].rstrip() + "…"

    def schedule_edit_notify(self, message_id: int, data: dict, changes: list[dict]):
        """Sammelt pro Feld den ersten und letzten Wert bis zum gemeinsamen Versand."""
        if message_id <= 0:
            return

        en = data.get("edit_notify")
        if not isinstance(en, dict):
            en = {}

        pending = en.get("pending")
        if not isinstance(pending, dict):
            pending = {}

        for ch in changes:
            key = str(ch.get("key") or "").strip()
            if not key:
                continue

            label = str(ch.get("label") or key)
            old = self.norm_text(ch.get("old"))
            new = self.norm_text(ch.get("new"))

            if key in pending and isinstance(pending.get(key), dict):
                pending[key]["new"] = new
                pending[key]["label"] = label
            else:
                pending[key] = {"label": label, "old": old, "new": new}

        en["pending"] = pending
        en["pending_updated_at"] = int(_now_local().timestamp())
        data["edit_notify"] = en

        self.queue_edit(message_id)

    async def send_edit_notify(self, message_id: int):
        """Liest aktuellen Stand, verschickt DM an Teilnehmer+Reservisten (ohne Owner), cleared pending."""
        data = await self.cog._get_search(message_id)
        if not data:
            return

        guild = self.cog.bot.get_guild(int(data.get("guild_id", 0)))
        if guild is None:
            return

        en = data.get("edit_notify")
        if not isinstance(en, dict):
            return

        pending = en.get("pending")
        if not isinstance(pending, dict) or not pending:
            return

        recipient_ids = self.collect_recipients(data)
        if not recipient_ids:
            en["pending"] = {}
            en["last_sent_at"] = int(_now_local().timestamp())
            data["edit_notify"] = en
            await self.cog._set_search(message_id, data)
            return

        day_iso = data.get("day_date_iso") or _now_local().date().isoformat()
        try:
            day_str = _format_day(dt.date.fromisoformat(str(day_iso)))
        except (TypeError, ValueError):
            day_str = str(day_iso)

        start_text = self.norm_text(data.get("start_text"))
        max_players = int(data.get("max_players", 2))
        participants = list(data.get("participants") or [])
        free = max(0, max_players - len(participants))

        jump = self.build_jump(guild, data)

        cat_emoji = _category_emoji(data)

        cat = str(data.get("category", "") or "").lower()
        change_type = "Gruppensuche"
        if cat == "muhhelfer":
            diff = str(data.get("difficulty", "normal")).lower()
            diff_label = "Schwer" if diff == "schwer" else "Normal"
            change_type = f"Muhhelfer ({diff_label})"
        elif cat == "spots":
            spot = str(data.get("spot_key", "") or "").lower()
            if spot == "olun":
                tier = str(data.get("olun_tier", "normal")).lower()
                tier_label = _olun_tier_label(tier)
                change_type = f"Gruppenspots – Olun ({tier_label})"
            else:
                change_type = f"Gruppenspots – {_spot_name(spot) if spot else '—'}"
        elif cat == "pilafe":
            change_type = "Pila Fe"
        elif cat == "atoraxxion":
            change_type = "Atoraxxion"
        elif cat == "altar":
            change_type = "Altar des Blutes"

        lines: list[str] = []
        CHANGE_EMOJIS = {
            "Tag": "📅",
            "Startzeit": "⏰",
            "Geplante Dauer": "⌛",
            "Max. Teilnehmer": "👥",
            "Gewünschte AP": "⚔️",
            "Host AP": "💪",
            "Notiz": "📝",
            "Run": "🏛️",
            "Menge": "📜",
        }
        for obj in pending.values():
            if not isinstance(obj, dict):
                continue

            label = str(obj.get("label") or "Änderung")
            old = self.truncate(self.norm_text(obj.get("old")), 180)
            new = self.truncate(self.norm_text(obj.get("new")), 180)

            if old == new:
                continue

            emoji = CHANGE_EMOJIS.get(label, "•")

            lines.append(f"{emoji} {label}: {old} → **{new}**")

        if not lines:
            en["pending"] = {}
            en["last_sent_at"] = int(_now_local().timestamp())
            data["edit_notify"] = en
            await self.cog._set_search(message_id, data)
            return

        header = (
            f"{cat_emoji} **Die Herde hat etwas angepasst…** {MUHKUH_EMOJI}\n\n"
            f"Typ: {change_type}\n"
            f"📅 Tag: {day_str}\n"
            f"⏰ Start: {start_text or '—'}\n"
            f"👥 Frei: {_fmt_number(free)}\n"
            f"🔗 {jump}\n"
        )
        changes_header = "\n── Geänderte Werte ──\n"
        text = header + changes_header + "\n".join(lines)
        if len(text) > 2000:
            text = text[:1980] + "… (gekürzt)"

        channel = guild.get_channel(int(data.get("channel_id", 0)))
        failed: list[int] = []

        for uid in recipient_ids:
            m = guild.get_member(uid)
            if not m:
                continue
            if self.member_has_no_dm_role(m):
                continue
            try:
                await m.send(text)
            except discord.HTTPException:
                failed.append(uid)

        if failed and isinstance(channel, discord.TextChannel):
            mentions = " ".join(f"<@{uid}>" for uid in failed)
            with contextlib.suppress(discord.HTTPException):
                await channel.send(
                    f"✏️ Änderung (DM nicht möglich): {mentions}\n{jump}",
                    allowed_mentions=discord.AllowedMentions(
                        users=True, roles=False, everyone=False
                    ),
                )

        en["pending"] = {}
        en["last_sent_at"] = int(_now_local().timestamp())
        data["edit_notify"] = en
        await self.cog._set_search(message_id, data)

    async def reminder_loop(self):
        await self.cog.bot.wait_until_red_ready()
        await self.cog.bot.wait_until_ready()
        while True:
            try:
                await self.process_due()
            except Exception:
                log.exception("Gruppensuchen konnten nicht geprüft werden")
            await asyncio.sleep(30)

    async def send_start_30m_reminder(self, guild: discord.Guild, message_id: int, data: dict):
        if not FEATURE_DM_REMINDERS:
            return

        channel = guild.get_channel(int(data.get("channel_id", 0)))
        jump = (
            f"https://discord.com/channels/{guild.id}/{int(data.get('channel_id', 0))}/{message_id}"
        )

        max_players = int(data.get("max_players", 2))
        participants = list(data.get("participants") or [])

        owner_id = int(data.get("owner_id", 0))
        free = max(0, max_players - len(participants))

        participants_dm = [uid for uid in participants if int(uid) != owner_id]

        day_iso = data.get("day_date_iso") or _now_local().date().isoformat()
        try:
            day_str = _format_day(dt.date.fromisoformat(day_iso))
        except (TypeError, ValueError):
            day_str = str(day_iso)

        start_text = data.get("start_text") or "—"

        failed: list[int] = []
        for uid in participants_dm:
            m = guild.get_member(int(uid))
            if not m:
                continue

            if self.member_has_no_dm_role(m):
                continue

            try:
                await m.send(
                    f"⏰ **Reminder:** In ~30 Minuten geht’s los.\n"
                    f"**Tag:** {day_str}\n"
                    f"**Start:** {start_text}\n"
                    f"{jump}"
                )
            except discord.HTTPException:
                failed.append(int(uid))

        if failed and isinstance(channel, discord.TextChannel):
            mentions = " ".join(f"<@{uid}>" for uid in failed)
            with contextlib.suppress(discord.HTTPException):
                await channel.send(
                    f"⏰ Reminder (DM fehlgeschlagen): {mentions}\n"
                    f"**Start:** {start_text} | {day_str}\n{jump}",
                    allowed_mentions=discord.AllowedMentions(
                        users=True, roles=False, everyone=False
                    ),
                )

        owner = guild.get_member(owner_id)
        if owner and not self.member_has_no_dm_role(owner):
            try:
                extra = (
                    f"\n⚠️ Es fehlen noch **{free}** Teilnehmer."
                    if free > 0
                    else "\n✅ Gruppe ist voll."
                )
                await owner.send(
                    f"⏰ **Reminder (Host):** In ~30 Minuten.\n"
                    f"**Tag:** {day_str}\n"
                    f"**Start:** {start_text}"
                    f"{extra}\n{jump}"
                )
            except discord.HTTPException:
                log.debug("Host-DM für %s nicht zustellbar", message_id)

    def queue_edit(self, mid: int):
        previous = self._edit_notify_tasks.get(mid)
        if previous is not None:
            previous.cancel()

        async def send():
            try:
                await asyncio.sleep(45)
                async with self.cog._lock_for(mid):
                    await self.send_edit_notify(mid)
            finally:
                if self._edit_notify_tasks.get(mid) is asyncio.current_task():
                    self._edit_notify_tasks.pop(mid, None)

        self._edit_notify_tasks[mid] = self.cog._spawn(send())

    async def process_due(self):
        guild = self.cog.bot.get_guild(GUILD_ID)
        if guild is None:
            return
        searches = await self.cog.config.guild(guild).searches()
        now = _now_local()
        for key, post in searches.items():
            try:
                if not isinstance(post, dict) or not due_action(post, now):
                    continue
                mid = int(key)
                async with self.cog._lock_for(mid):
                    current = await self.cog._get_search(mid)
                    if not current:
                        continue
                    action = due_action(current, now)
                    if action == "close":
                        current.update(is_closed=True, auto_closed_at=int(now.timestamp()))
                    elif action == "remind":
                        await self.send_start_30m_reminder(guild, mid, current)
                        reminders = current.get("reminders") or {}
                        reminders["start_30m"] = int(now.timestamp())
                        current["reminders"] = reminders
                    else:
                        continue
                    await self.cog._save_search(current)
                if action == "close":
                    await self.cog._refresh_search(current)
            except Exception:
                log.exception("Terminprüfung für Gruppensuche %s fehlgeschlagen", key)

    async def ping(self, interaction: discord.Interaction, message_id: int, kind: str):
        if not interaction.response.is_done():
            await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        if not guild or guild.id != GUILD_ID:
            return
        async with self.cog._lock_for(message_id):
            data = await self.cog._get_search(message_id)
            if not data or data.get("is_closed"):
                await self.cog._ephemeral_notice(
                    interaction, "Diese Suche ist geschlossen oder nicht mehr vorhanden."
                )
                return
            if not self.cog.can_manage(interaction, data):
                await self.cog._ephemeral_notice(
                    interaction, "Das darf nur der Ersteller (oder Admin/Offizier)."
                )
                return
            channel = guild.get_channel(int(data["channel_id"]))
            if not isinstance(channel, discord.TextChannel):
                await self.cog._ephemeral_notice(interaction, "Channel nicht gefunden.")
                return
            participants = data.get("participants") or []
            day = _format_day(dt.date.fromisoformat(data["day_date_iso"]))
            start = data.get("start_text") or "—"
            jump = f"https://discord.com/channels/{guild.id}/{channel.id}/{message_id}"
            if kind == "type":
                role = discord.Object(id=self.cog.ping_role_override or int(data["ping_role_id"]))
                allowed = discord.AllowedMentions(roles=[role], users=False, everyone=False)
                free = max(0, int(data.get("max_players", 2)) - len(participants))
                text = f"<@&{role.id}> | {day} | Start: {start} | Frei: {free}\n{jump}"
            else:
                ids = participants if kind == "participants" else _reservist_ids(data)
                if not ids:
                    await self.cog._ephemeral_notice(
                        interaction, "ℹ️ Aktuell ist niemand auf dieser Liste eingetragen."
                    )
                    return
                allowed = discord.AllowedMentions(
                    users=[discord.Object(id=int(uid)) for uid in ids], roles=False, everyone=False
                )
                mentions = " ".join(f"<@{uid}>" for uid in ids)
                label = "📣 Teilnehmer-Ping" if kind == "participants" else "🟨 Ping Reservisten"
                text = f"{mentions}\n{label} | {day} | Start: {start}\n{jump}"
            now = int(_now_local().timestamp())
            cooldowns = data.get("ping_cd") or {}
            delay = (
                PARTICIPANT_PING_COOLDOWN_SECONDS
                if kind == "participants"
                else PING_COOLDOWN_SECONDS
            )
            remaining = delay + int(cooldowns.get(kind) or 0) - now
            if remaining > 0:
                await self.cog._ephemeral_notice(
                    interaction, f"⏳ Ping wieder {_format_remaining(remaining)} möglich."
                )
                return
            try:
                await channel.send(text, allowed_mentions=allowed)
            except discord.HTTPException:
                await self.cog._ephemeral_notice(
                    interaction, "❌ Ping konnte nicht gesendet werden."
                )
                return
            cooldowns[kind] = now
            data["ping_cd"] = cooldowns
            await self.cog._save_search(data)
        await self.cog._ephemeral_notice(interaction, "✅ Ping gesendet.")
