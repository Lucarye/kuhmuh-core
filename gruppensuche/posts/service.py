from __future__ import annotations

from typing import TYPE_CHECKING

import discord

from ..core import log
from ..core.timing import _now_local
from ..games import game_for
from ..games.template import CreationSession
from ..settings import GUILD_ID
from .rendering import build_public_embed
from .views import ClosedPostView

if TYPE_CHECKING:
    from ..base import SearchCog


class Posts:
    def __init__(self, cog: SearchCog):
        self.cog = cog

    async def register_all_persistent_views(self):
        guild = self.cog.bot.get_guild(GUILD_ID)
        if guild is None:
            return
        data = await self.cog.config.guild(guild).searches()
        if not data:
            return

        for mid_str, post in data.items():
            if not isinstance(post, dict) or not str(mid_str).isdecimal():
                log.warning("Ungültige Suchreferenz %r übersprungen", mid_str)
                continue
            if game_for(post) is None:
                continue
            mid = int(mid_str)
            notify = post.get("edit_notify")
            if isinstance(notify, dict) and notify.get("pending"):
                self.cog.notifications.queue_edit(mid)
            view = self.make_view(mid, post)
            self.cog._track_view(mid, view)

            try:
                channel = guild.get_channel(int(post.get("channel_id", 0)))
                if not isinstance(channel, discord.TextChannel):
                    continue
                message = await channel.fetch_message(mid)
                if not self.message_has_view(message, view):
                    await self.attach_view_and_verify(channel, mid, view)
                    self.cog._log(
                        "info",
                        "STARTUP",
                        "public post buttons reconciled",
                        message_id=mid,
                        channel_id=channel.id,
                        existing_components=self.component_count(message),
                        expected_components=len(view.children),
                    )
            except discord.NotFound:
                continue
            except Exception as exc:
                self.cog._log(
                    "warning",
                    "STARTUP",
                    "public post button recovery failed",
                    message_id=mid,
                    channel_id=post.get("channel_id"),
                    error=f"{type(exc).__name__}: {exc}",
                )

    @staticmethod
    def component_count(message: discord.Message) -> int:
        return sum(len(getattr(row, "children", [])) for row in (message.components or []))

    @classmethod
    def message_has_view(cls, message: discord.Message, view: discord.ui.View) -> bool:
        actual_ids = [
            str(getattr(child, "custom_id", "") or "")
            for row in (message.components or [])
            for child in getattr(row, "children", [])
        ]
        expected_ids = [str(getattr(child, "custom_id", "") or "") for child in view.children]
        return len(actual_ids) == len(expected_ids) and set(actual_ids) == set(expected_ids)

    async def attach_view_and_verify(
        self,
        channel: discord.TextChannel,
        message_id: int,
        view: discord.ui.View,
        message: discord.Message | None = None,
    ) -> discord.Message:
        last_message: discord.Message | None = None
        for attempt in range(1, 4):
            if message is None:
                message = await channel.fetch_message(message_id)
            edited_message = await message.edit(view=view)
            if edited_message is not None and self.message_has_view(edited_message, view):
                return edited_message
            last_message = await channel.fetch_message(message_id)
            if self.message_has_view(last_message, view):
                return last_message
            message = last_message
            self.cog._log(
                "warning",
                "VIEW",
                "public post button verification failed",
                message_id=message_id,
                channel_id=channel.id,
                attempt=attempt,
                actual_components=self.component_count(last_message),
                expected_components=len(view.children),
            )

        raise RuntimeError(
            f"Button-View konnte für Nachricht {message_id} nicht verifiziert werden."
        )

    async def refresh_public_message(self, data: dict):
        guild = self.cog.bot.get_guild(GUILD_ID)
        if guild is None:
            return
        channel = guild.get_channel(int(data.get("channel_id") or 0))
        mid = int(data.get("message_id") or 0)
        if not isinstance(channel, discord.TextChannel) or not mid:
            await self.cog._log_event(
                guild,
                "error",
                "Gruppensuche",
                "Public Post Refresh Failed",
                "Zielkanal oder Nachrichten-ID der Gruppensuche fehlt.",
            )
            return
        view = self.make_view(mid, data)
        try:
            msg = await channel.fetch_message(mid)
            await msg.edit(embed=build_public_embed(guild, data), view=view)
        except discord.HTTPException:
            log.exception("Aktualisierung der Gruppensuche %s fehlgeschlagen", mid)
            await self.cog._log_event(
                guild,
                "error",
                "Gruppensuche",
                "Public Post Refresh Failed",
                "Die Gruppensuche konnte nicht aktualisiert werden. Bitte Post und Bot-Rechte prüfen.",
                channel=channel,
            )
            return
        self.cog._track_view(mid, view)

    def make_view(self, mid: int, data: dict) -> discord.ui.View:
        game = game_for(data)
        if game is None:
            raise LookupError("Das Spiel für diesen Post ist nicht verfügbar.")
        if data.get("is_closed"):
            return ClosedPostView(self.cog, mid, allow_delete=game.rules.delete_when_closed)
        return game.rules.view(self.cog, mid, data)

    async def create(
        self, interaction: discord.Interaction, session: CreationSession, *, draft: dict
    ):
        guild = interaction.guild
        if (
            guild is None
            or guild.id != GUILD_ID
            or session.guild_id != guild.id
            or session.user_id != interaction.user.id
            or not isinstance(interaction.user, discord.Member)
        ):
            await self.cog._ephemeral_notice(interaction, "❌ Ungültige Sitzung.")
            return

        if error := self.cog.creation_error(interaction):
            await self.cog._ephemeral_notice(interaction, error)
            return
        channel = interaction.channel
        if not isinstance(channel, discord.TextChannel):
            return
        if session.submitted:
            await self.cog._ephemeral_notice(interaction, "Diese Suche wurde bereits abgeschickt.")
            return
        # Zwei gleichzeitig abgeschickte Formulare dürfen keinen doppelten Post auslösen.
        session.submitted = True
        if await self._publish(interaction, guild, channel, draft, session) is None:
            return
        if session.wizard_interaction:
            try:
                await session.wizard_interaction.edit_original_response(
                    content="✅ Gruppensuche erstellt.", embed=None, view=None
                )
            except discord.HTTPException:
                log.warning("Wizard konnte nach erfolgreicher Erstellung nicht geschlossen werden.")

    async def _publish(
        self,
        interaction: discord.Interaction,
        guild: discord.Guild,
        channel: discord.TextChannel,
        data: dict,
        session: CreationSession,
    ) -> discord.Message | None:
        """Speichert beide Sucharten unter der ID des öffentlichen Posts."""
        now = int(_now_local().timestamp())
        data.update(
            guild_id=guild.id,
            channel_id=channel.id,
            owner_id=interaction.user.id,
            message_id=0,
            reservists=[],
            auto_queue=[],
            is_closed=False,
            auto_closed_at=0,
            created_at=now,
            updated_at=now,
            ping_cd={},
        )
        role = data.get("ping_role_id")
        content = f"<@&{role}>" if role else None
        allowed = discord.AllowedMentions.none()
        if role:
            allowed.roles = [discord.Object(id=role)]
        msg: discord.Message | None = None

        try:
            msg = await channel.send(
                content=content,
                embed=build_public_embed(guild, data),
                allowed_mentions=allowed,
            )
            data["message_id"] = msg.id
            self.cog._log(
                "info",
                "CREATE",
                "message created",
                message_id=msg.id,
                guild_id=guild.id,
                channel_id=channel.id,
                owner_id=interaction.user.id,
                category=data["category"],
            )

            async with self.cog.config.guild(guild).searches() as searches:
                searches[str(msg.id)] = data
            self.cog._log(
                "info",
                "CREATE",
                "search entry saved",
                message_id=msg.id,
                guild_id=guild.id,
                channel_id=channel.id,
            )

            view = self.make_view(msg.id, data)
            await self.attach_view_and_verify(channel, msg.id, view, message=msg)

            self.cog._track_view(msg.id, view)

        except Exception:
            log.exception("Erstellen einer Gruppensuche in Kanal %s fehlgeschlagen", channel.id)
            await self.cog._log_event(
                guild,
                "error",
                "Gruppensuche",
                "Create Failed",
                "Die Gruppensuche konnte nicht vollständig erstellt werden. Bitte Post und gespeicherten Eintrag prüfen.",
                channel=channel,
            )

            if msg is not None:
                try:
                    await msg.delete()
                except discord.NotFound:
                    pass
                except discord.HTTPException:
                    log.exception("Rücknahme von Post %s fehlgeschlagen", msg.id)
                    await self.cog._ephemeral_notice(
                        interaction,
                        "⚠️ Die Suche ist unvollständig. Bitte prüfe den vorhandenen Post.",
                    )
                    return
                await self.cog._del_search(msg.id)
            session.submitted = False

            await self.cog._ephemeral_notice(
                interaction,
                "❌ Die Gruppensuche konnte nicht vollständig erstellt werden. Bitte versuche es erneut.",
                ephemeral=True,
            )
            return

        self.cog._dispatch_dashboard_update(guild.id)

        return msg

    async def set_closed(
        self, interaction: discord.Interaction, message_id: int, *, closed: bool
    ) -> bool:
        if not interaction.response.is_done():
            await interaction.response.defer(ephemeral=True)
        async with self.cog._lock_for(message_id):
            data = await self.cog._get_search(message_id)
            if not data or not self.cog.can_manage(interaction, data):
                await self.cog._ephemeral_notice(
                    interaction, "❌ Keine Berechtigung oder Suche nicht gefunden."
                )
                return False
            if bool(data.get("is_closed")) == closed:
                return True
            data["is_closed"] = closed
            await self.cog._save_search(data)
        await self.cog._refresh_search(data)
        if not closed:
            await self.cog._ephemeral_notice(interaction, "✅ Suche wieder geöffnet.")
        return True

    async def delete_search(self, interaction: discord.Interaction, message_id: int) -> bool:
        guild = interaction.guild
        if not guild or guild.id != GUILD_ID:
            return False
        async with self.cog._lock_for(message_id):
            data = await self.cog._get_search(message_id)
            if not data or not self.cog.can_manage(interaction, data):
                return False
            channel = guild.get_channel(int(data.get("channel_id") or 0))
            if not isinstance(channel, discord.TextChannel):
                await self.cog._log_event(
                    guild,
                    "error",
                    "Gruppensuche",
                    "Delete Failed",
                    "Der Zielkanal fehlt. Der Eintrag der Gruppensuche bleibt erhalten.",
                )
                return False
            try:
                message = await channel.fetch_message(message_id)
                await message.delete()
            except discord.HTTPException as exc:
                if exc.code != 10008:
                    await self.cog._log_event(
                        guild,
                        "error",
                        "Gruppensuche",
                        "Delete Failed",
                        "Die Nachricht konnte nicht entfernt werden. Der Eintrag der Gruppensuche bleibt erhalten.",
                        channel=channel,
                    )
                    return False
            await self.cog._del_search(message_id)
        self.cog._dispatch_dashboard_update(guild.id)
        return True
