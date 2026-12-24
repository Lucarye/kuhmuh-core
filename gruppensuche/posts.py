from __future__ import annotations

from typing import TYPE_CHECKING

import discord

from .categories import _allowed_party_range
from .core import log
from .core.access import _is_admin_only
from .core.timing import _now_local
from .games.bdo.helpers import _spot_name, _sync_easter_egg_text
from .games.bdo.settings import (
    ACTIVE_SPOTS,
    ENABLED_CATEGORIES,
    ROLE_ALTAR_ID,
    ROLE_ATORAXXION_ID,
    ROLE_NORMAL_ID,
    ROLE_OLUN_DEHKIA1_ID,
    ROLE_OLUN_DEHKIA2_ID,
    ROLE_OLUN_NORMAL_ID,
    ROLE_PILAFE_ID,
    ROLE_SCHWER_ID,
    SPOT_PING_ROLE,
)
from .post_views import ClosedPostView, PublicPostView
from .rendering import build_public_embed
from .session import WizardSession
from .settings import FEATURE_POST_IN_CURRENT_CHANNEL, GUILD_ID, TEST_CHANNEL_ID, TEST_ROLE_ID

if TYPE_CHECKING:
    from .base import SearchCog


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
        if data.get("is_closed"):
            return ClosedPostView(self.cog, mid)
        view = PublicPostView(self.cog, mid, category=data.get("category"))
        self.apply_dynamic_button_labels(view, data)
        return view

    def apply_dynamic_button_labels(self, view: discord.ui.View, data: dict):
        label = "Rollen-Ping"
        cat = str(data.get("category", "")).lower()

        if cat == "muhhelfer":
            diff = str(data.get("difficulty", "normal")).lower()
            label = f"Rollen-Ping ({'Schwer' if diff == 'schwer' else 'Normal'})"

        elif cat == "spots":
            spot = str(data.get("spot_key", "")).lower()
            if spot == "olun":
                tier = str(data.get("olun_tier", "normal")).lower()
                tier_label = {"normal": "Normal", "dehkia1": "Dehkia1", "dehkia2": "Dehkia2"}.get(
                    tier, tier
                )
                label = f"Rollen-Ping (Olun {tier_label})"
            else:
                label = f"Rollen-Ping ({_spot_name(spot)})" if spot else "Rollen-Ping"

        elif cat == "pilafe":
            label = "Rollen-Ping (Pila Fe)"

        elif cat == "atoraxxion":
            label = "Rollen-Ping (Atoraxxion)"

        elif cat == "altar":
            label = "Rollen-Ping (Altar)"

        for item in view.children:
            if isinstance(item, discord.ui.Button) and (item.custom_id or "").startswith(
                "gst:pingtype:"
            ):
                item.label = label
                item.emoji = "🔔"
                break

    async def create_public_post_from_session(
        self, interaction: discord.Interaction, session: WizardSession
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

        if not interaction.permissions.send_messages:
            await self.cog._ephemeral_notice(
                interaction, "❌ Du darfst in diesem Kanal keine Nachricht senden."
            )
            return
        if session.submitted:
            await self.cog._ephemeral_notice(interaction, "Diese Suche wurde bereits abgeschickt.")
            return

        cat = session.category or ""

        if not ENABLED_CATEGORIES.get(cat) or (
            cat == "spots" and session.spot_key not in ACTIVE_SPOTS
        ):
            await self.cog._ephemeral_notice(
                interaction, "❌ Diese Kategorie oder dieser Spot ist nicht verfügbar."
            )
            return

        channel: discord.TextChannel | None = None

        if FEATURE_POST_IN_CURRENT_CHANNEL:
            if isinstance(interaction.channel, discord.TextChannel):
                channel = interaction.channel
        else:
            ch = guild.get_channel(TEST_CHANNEL_ID)
            if isinstance(ch, discord.TextChannel):
                channel = ch

        if channel is None:
            await self.cog._ephemeral_notice(
                interaction,
                "Ich konnte keinen Ziel-Textchannel bestimmen (kein Zugriff / falscher Channel-Typ).",
            )
            return

        day_iso = session.day_date_iso or _now_local().date().isoformat()
        max_players = session.max_players or 0
        low, high = _allowed_party_range(cat)
        if not (1 if _is_admin_only(interaction.user) else low) <= max_players <= high:
            await self.cog._ephemeral_notice(interaction, "❌ Ungültige Teilnehmerzahl.")
            return
        owner_id = interaction.user.id

        if session.category == "muhhelfer":
            ping_role_id = ROLE_SCHWER_ID if session.difficulty == "schwer" else ROLE_NORMAL_ID

        elif session.category == "spots":
            if (session.spot_key or "") == "olun":
                tier = (session.olun_tier or "").lower()
                if tier == "dehkia1":
                    ping_role_id = ROLE_OLUN_DEHKIA1_ID
                elif tier == "dehkia2":
                    ping_role_id = ROLE_OLUN_DEHKIA2_ID
                else:
                    ping_role_id = ROLE_OLUN_NORMAL_ID
            else:
                ping_role_id = SPOT_PING_ROLE.get(session.spot_key or "", TEST_ROLE_ID)

        elif session.category == "atoraxxion":
            ping_role_id = ROLE_ATORAXXION_ID

        elif session.category == "altar":
            ping_role_id = ROLE_ALTAR_ID

        else:
            ping_role_id = ROLE_PILAFE_ID

        ping_role_id = self.cog.ping_role_override or ping_role_id
        data: dict = {
            "guild_id": guild.id,
            "channel_id": channel.id,
            "message_id": 0,
            "owner_id": owner_id,
            "auto_closed_at": 0,
            "category": session.category,
            "day_date_iso": day_iso,
            "max_players": max_players,
            "participants": [owner_id],
            "reservists": [],
            "is_closed": False,
            "ping_role_id": ping_role_id,
            "created_at": int(_now_local().timestamp()),
            "updated_at": int(_now_local().timestamp()),
            "ping_cd": {},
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

        embed = build_public_embed(guild, data)

        content = f"<@&{ping_role_id}>"
        allowed = discord.AllowedMentions(
            roles=[discord.Object(id=ping_role_id)], users=False, everyone=False
        )

        # Noch vor dem ersten await reservieren, damit zwei Formulare keinen doppelten Ping auslösen.
        session.submitted = True
        msg: discord.Message | None = None

        try:
            msg = await channel.send(
                content=content,
                embed=embed,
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
                owner_id=owner_id,
                category=session.category,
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

        try:
            if session.wizard_interaction:
                await session.wizard_interaction.edit_original_response(
                    content="✅ Gruppensuche erstellt.",
                    embed=None,
                    view=None,
                )
        except discord.HTTPException:
            log.warning("Wizard konnte nach erfolgreicher Erstellung nicht geschlossen werden.")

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
