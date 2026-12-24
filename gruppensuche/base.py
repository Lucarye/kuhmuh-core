from __future__ import annotations

import asyncio
from weakref import WeakValueDictionary

import discord
from redbot.core import Config, commands
from redbot.core.bot import Red

from .core import log
from .core.access import _has_mod_rights, _member_from_interaction
from .core.participation import Participation
from .core.roster import _reservist_ids, _reservist_map
from .core.timing import _now_local
from .games import GAMES, game_for
from .games.menu import GameMenu
from .games.template import CreationSession
from .posts.notifications import Notifications
from .posts.service import Posts
from .settings import DEV_ALERT_ROLE_ID, GUILD_ID, LOG_CHANNEL_ID


class SearchCog(commands.Cog):
    creation_channel_id: int | None = None
    no_dm_role_id: int
    ping_role_override: int | None = None

    def __init__(self, bot: Red):
        self.bot = bot
        self.config = Config.get_conf(self, identifier=935771234123, force_registration=True)
        self.config.register_guild(searches={})
        self._post_locks: WeakValueDictionary[int, asyncio.Lock] = WeakValueDictionary()
        self._tasks: set[asyncio.Task] = set()
        self._views: dict[int, discord.ui.View] = {}
        self._dashboard_task: asyncio.Task | None = None
        self._refresh_pending = False
        self.games = GAMES
        self.posts = Posts(self)
        self.participation = Participation(self)
        self.notifications = Notifications(self)

    async def cog_load(self):
        self._spawn(self._startup())
        self._spawn(self.notifications.reminder_loop())

    def _spawn(self, job):
        task = asyncio.create_task(job)
        self._tasks.add(task)
        task.add_done_callback(self._finished)
        return task

    def _finished(self, task: asyncio.Task):
        self._tasks.discard(task)
        if not task.cancelled() and (error := task.exception()):
            log.error("Hintergrundaufgabe fehlgeschlagen", exc_info=error)

    async def _startup(self):
        await self.bot.wait_until_red_ready()
        await self.bot.wait_until_ready()
        await self.posts.register_all_persistent_views()

    def _track_view(self, mid: int, view: discord.ui.View):
        old = self._views.get(mid)
        if old is not None and old is not view:
            old.stop()
        self._views[mid] = view
        self.bot.add_view(view, message_id=mid)

    async def cog_unload(self):
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._tasks.clear()
        for view in self._views.values():
            view.stop()
        self._views.clear()
        self.notifications._edit_notify_tasks.clear()

    def creation_error(self, interaction: discord.Interaction) -> str | None:
        if interaction.guild_id != GUILD_ID or not isinstance(interaction.user, discord.Member):
            return "❌ Nur auf dem KuhMuh-Server verfügbar."
        channel = interaction.channel
        if self.creation_channel_id is not None and (
            channel is None or channel.id != self.creation_channel_id
        ):
            return f"❌ Bitte erstelle deine Gruppensuche in <#{self.creation_channel_id}>."
        if not isinstance(channel, discord.TextChannel):
            return "❌ Bitte verwende einen Textkanal."
        if not interaction.permissions.send_messages:
            return "❌ Du darfst in diesem Kanal keine Nachricht senden."
        return None

    async def start(self, interaction: discord.Interaction):
        if error := self.creation_error(interaction):
            await self._ephemeral_notice(interaction, error)
            return
        await interaction.response.defer(ephemeral=True)
        session = CreationSession(
            user_id=interaction.user.id, guild_id=GUILD_ID, wizard_interaction=interaction
        )
        view = GameMenu(self, session)
        await interaction.edit_original_response(embed=view.embed(), view=view)

    def _log_console(self, level: str, module: str, event: str, **kwargs):
        base = f"[KUHMUH][{module.upper()}][{event.upper()}][{level.upper()}]"
        if kwargs:
            details = " ".join(f"{k}={v}" for k, v in kwargs.items())
            getattr(log, level.lower(), log.info)(f"{base} {details}")
        else:
            getattr(log, level.lower(), log.info)(base)

    async def _log_event(
        self,
        guild: discord.Guild,
        level: str,
        module: str,
        event: str,
        description: str,
        *,
        channel: discord.TextChannel | None = None,
    ):
        self._log_console(level, module, event, guild_id=guild.id)

        ch = guild.get_channel(LOG_CHANNEL_ID)
        if not isinstance(ch, discord.TextChannel):
            return

        permissions = ch.permissions_for(guild.me)
        if not (permissions.send_messages and permissions.embed_links):
            return
        emoji_map = {
            "info": "ℹ️",
            "warn": "⚠️",
            "error": "❌",
        }
        emoji = emoji_map.get(level.lower(), "ℹ️")

        embed = discord.Embed(
            title=f"{emoji} Kuhmuh System Log",
            description=description + "\n\nTechnische Details siehe Serverkonsole.",
            color=discord.Color.orange() if level.lower() != "error" else discord.Color.red(),
        )

        embed.add_field(name="Modul", value=module, inline=True)
        embed.add_field(name="Event", value=event, inline=True)
        embed.add_field(name="Server", value=guild.name, inline=True)

        if channel:
            embed.add_field(name="Channel", value=channel.mention, inline=True)

        embed.set_footer(text="Kuhmuh Bot • Systemmeldung")

        content = None
        if level.lower() == "error" and DEV_ALERT_ROLE_ID:
            content = f"<@&{DEV_ALERT_ROLE_ID}>"

        try:
            await ch.send(
                content=content,
                embed=embed,
                allowed_mentions=discord.AllowedMentions(
                    roles=[discord.Object(id=DEV_ALERT_ROLE_ID)], users=False, everyone=False
                ),
            )
        except discord.HTTPException:
            log.exception("Systemmeldung für %s nicht zugestellt", event)

    @staticmethod
    def _log(level: str, log_category: str, message: str, **fields):
        details = " ".join(f"{key}={value}" for key, value in fields.items())
        getattr(log, level)(
            "[Kuhmuh-Gruppensuche][%s] %s%s",
            log_category,
            message,
            f" | {details}" if details else "",
        )

    def _lock_for(self, message_id: int) -> asyncio.Lock:
        # Die wartenden Coroutinen halten das Lock bis zur Freigabe am Leben.
        if (lock := self._post_locks.get(message_id)) is None:
            lock = asyncio.Lock()
            self._post_locks[message_id] = lock
        return lock

    async def _edit_or_send_ephemeral(
        self, interaction: discord.Interaction, embed: discord.Embed, view: discord.ui.View
    ):
        msg = interaction.message
        if msg is not None and msg.flags.ephemeral:
            try:
                if interaction.response.is_done():
                    await interaction.edit_original_response(embed=embed, view=view)
                else:
                    await interaction.response.edit_message(embed=embed, view=view)
                return
            except discord.HTTPException:
                log.warning("Wizard konnte nicht aktualisiert werden", exc_info=True)
        await self._ephemeral_notice(interaction, embed=embed, view=view)

    async def _ephemeral_notice(
        self,
        interaction: discord.Interaction,
        text: str | None = None,
        *,
        embed: discord.Embed | None = None,
        view: discord.ui.View | None = None,
        allowed_mentions: discord.AllowedMentions | None = None,
        ephemeral: bool = True,
    ):
        """
        Ack-sicherer Responder (ephemeral + nicht-ephemeral):
        - Wenn noch NICHT geantwortet: interaction.response.send_message(...)
        - Wenn schon geantwortet: interaction.followup.send(...)
        Unterstützt content / embed / view / allowed_mentions.
        """
        try:
            payload: dict = {"ephemeral": ephemeral}

            if text is not None:
                payload["content"] = text
            if embed is not None:
                payload["embed"] = embed
            if view is not None:
                payload["view"] = view
            if allowed_mentions is not None:
                payload["allowed_mentions"] = allowed_mentions

            if interaction.response.is_done():
                await interaction.followup.send(**payload)
            else:
                await interaction.response.send_message(**payload)

        except discord.HTTPException as exc:
            self._log(
                "warning",
                "WIZARD_UI",
                "ephemeral notice failed",
                user_id=interaction.user.id,
                error=type(exc).__name__,
            )

    async def _get_search(self, message_id: int) -> dict | None:
        record = await self.config.guild_from_id(GUILD_ID).get_raw(
            "searches", str(message_id), default=None
        )
        if not isinstance(record, dict):
            return None
        game = game_for(record)
        if game is None:
            return None
        record.setdefault("message_id", message_id)
        record.setdefault("guild_id", GUILD_ID)
        # Alte Wartelisten einmalig beim nächsten Speichern normalisieren.
        for key in ("participants", "reservists", "auto_queue"):
            if key in record:
                record[key] = [int(uid) for uid in record[key] or []]
        if "waitlist" in record:
            record["reservists"] = _reservist_ids(record)
            record.pop("waitlist")
        for suffix in game.rules.member_fields:
            legacy = "waitlist_" + suffix
            if legacy in record:
                key = "reservist_" + suffix
                record[key] = _reservist_map(record, key, legacy)
                record.pop(legacy)
        return record

    async def _set_search(self, message_id: int, data: dict):
        async with self.config.guild_from_id(GUILD_ID).searches() as searches:
            if str(message_id) not in searches:
                raise LookupError(f"Gruppensuche {message_id} nicht mehr vorhanden")
            searches[str(message_id)] = data

    async def _del_search(self, message_id: int):
        async with self.config.guild_from_id(GUILD_ID).searches() as searches:
            searches.pop(str(message_id), None)
        if view := self._views.pop(message_id, None):
            view.stop()
        if task := self.notifications._edit_notify_tasks.pop(message_id, None):
            task.cancel()

    def _dispatch_dashboard_update(self, guild_id: int):
        if guild_id != GUILD_ID:
            return
        self.bot.dispatch("gruppensuche_updated", guild_id)
        self._refresh_pending = True
        if self._dashboard_task is None or self._dashboard_task.done():
            self._dashboard_task = self._spawn(self._refresh_dashboard())

    async def _refresh_dashboard(self):
        while self._refresh_pending:
            await asyncio.sleep(2)
            self._refresh_pending = False
            dashboard = self.bot.get_cog("Gruppenübersicht")
            if dashboard and hasattr(dashboard, "force_refresh_all"):
                await dashboard.force_refresh_all(GUILD_ID)

    @staticmethod
    def can_manage(interaction: discord.Interaction, data: dict) -> bool:
        if interaction.guild_id != GUILD_ID:
            return False
        if interaction.user.id == int(data.get("owner_id") or 0):
            return True
        member = _member_from_interaction(interaction)
        return bool(member and _has_mod_rights(member))

    async def _save_search(self, data: dict):
        data["updated_at"] = int(_now_local().timestamp())
        await self._set_search(int(data["message_id"]), data)

    async def _refresh_search(self, data: dict):
        mid = int(data["message_id"])
        async with self._lock_for(mid):
            current = await self._get_search(mid)
            if current:
                await self.posts.refresh_public_message(current)
        self._dispatch_dashboard_update(GUILD_ID)
