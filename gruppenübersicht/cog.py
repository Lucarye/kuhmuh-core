from __future__ import annotations

import asyncio
import datetime as dt
import logging

import discord
from discord.ext import tasks
from redbot.core import Config, app_commands, commands
from redbot.core.bot import Red

from .rendering import BERLIN, render_dashboard
from .settings import (
    ADMIN_ROLE_ID,
    DASHBOARD_CONFIG_IDENTIFIER,
    DASHBOARD_EVENT_COOLDOWN_SECONDS,
    DASHBOARD_REFRESH_MINUTES,
    DEV_ROLE_ID,
    GUILD_ID,
    LOG_CHANNEL_ID,
    MISSING_POST_CLEANUP_MINUTES,
    OFFIZIER_ROLE_ID,
)
from .views import DashboardDMView

log = logging.getLogger("red.kuhmuh.dashboard")
SOURCES = {"live": "Gruppensuche", "test": "GruppensucheTest"}


def _has_role(member: discord.Member, role_id: int) -> bool:
    if not role_id:
        return False
    return any(r.id == int(role_id) for r in getattr(member, "roles", []))


def _can_post_dashboard(member: discord.Member) -> bool:
    # Posten nur Admin
    return _has_role(member, ADMIN_ROLE_ID)


def _can_refresh_dashboard(member: discord.Member) -> bool:
    # Refresh Admin + Offizier
    return _has_role(member, ADMIN_ROLE_ID) or _has_role(member, OFFIZIER_ROLE_ID)


class Gruppenübersicht(commands.Cog):
    """Sieben-Tage-Übersicht für die Gruppensuche."""

    ADMIN_HUB_ENABLED = True

    def get_admin_panel(self):
        from .admin import build_panel

        return build_panel(self)

    def __init__(self, bot: Red):
        self.bot = bot
        self.config = Config.get_conf(
            self, identifier=DASHBOARD_CONFIG_IDENTIFIER, force_registration=True
        )
        self.config.register_guild(
            dashboard_live_channel_id=None,
            dashboard_live_message_id=None,
            dashboard_test_channel_id=None,
            dashboard_test_message_id=None,
        )
        self._locks = {key: asyncio.Lock() for key in SOURCES}
        self._failures = dict.fromkeys(SOURCES, 0)
        self._last_alert: dict[str, dt.datetime] = {}
        self._views: dict[str, DashboardDMView] = {}

    async def cog_load(self):
        for key in SOURCES:
            self._views[key] = DashboardDMView(key)
            self.bot.add_view(self._views[key])
        self._dashboard_refresh_loop.start()

    async def cog_unload(self):
        self._dashboard_refresh_loop.cancel()
        for view in self._views.values():
            view.stop()

    @app_commands.guilds(discord.Object(id=GUILD_ID))
    @app_commands.command(
        name="dashboard", description="Dashboard posten/verschieben oder refreshen."
    )
    @app_commands.choices(
        bereich=[
            app_commands.Choice(name="LIVE", value="live"),
            app_commands.Choice(name="TEST", value="test"),
        ],
        aktion=[
            app_commands.Choice(name="Posten / Verschieben", value="post"),
            app_commands.Choice(name="Refresh", value="refresh"),
        ],
    )
    async def dashboard_command(
        self,
        interaction: discord.Interaction,
        bereich: app_commands.Choice[str],
        aktion: app_commands.Choice[str],
    ) -> None:
        await self.run_dashboard(interaction, bereich.value, aktion.value, interaction.channel)

    async def run_dashboard(
        self, interaction: discord.Interaction, which: str, action: str, channel=None
    ) -> None:
        await interaction.response.defer(ephemeral=True, thinking=True)
        guild = interaction.guild
        if not guild or guild.id != GUILD_ID:
            await interaction.followup.send(
                "Dieser Command ist nur für unsere Guild vorgesehen.", ephemeral=True
            )
            return

        if not isinstance(interaction.user, discord.Member):
            await interaction.followup.send("❌ Servermitglied erforderlich.", ephemeral=True)
            return

        post = action == "post"
        if which not in SOURCES or action not in {"post", "refresh"}:
            result = "❌ Ungültige Auswahl."
        elif post and not _can_post_dashboard(interaction.user):
            result = "❌ Nur Admins dürfen das Dashboard posten oder verschieben."
        elif not _can_refresh_dashboard(interaction.user):
            result = "❌ Nur Admins und Offiziere dürfen aktualisieren."
        elif post and (
            not isinstance(channel, discord.TextChannel) or channel.guild.id != guild.id
        ):
            result = "❌ Bitte in einem Textkanal ausführen."
        else:
            result = await self._refresh_dashboard(guild, which, channel if post else None)
        await interaction.followup.send(result, ephemeral=True)

    async def force_refresh_all(self, guild_id: int):
        if guild_id == GUILD_ID and (guild := self.bot.get_guild(guild_id)):
            for key in SOURCES:
                await self._refresh_dashboard(guild, key)

    @tasks.loop(minutes=DASHBOARD_REFRESH_MINUTES)
    async def _dashboard_refresh_loop(self):
        await self.force_refresh_all(GUILD_ID)

    @_dashboard_refresh_loop.before_loop
    async def _before_dashboard_refresh_loop(self):
        await self.bot.wait_until_red_ready()
        await self.bot.wait_until_ready()

    async def _refresh_dashboard(
        self, guild: discord.Guild, which: str, target: discord.TextChannel | None = None
    ) -> str:
        async with self._locks[which]:
            try:
                result = await self._update(guild, which, target)
            except Exception:
                log.exception("Dashboard %s konnte nicht aktualisiert werden", which)
                self._failures[which] += 1
                if self._failures[which] >= 3:
                    await self._alert(guild, which)
                return "⚠️ Aktualisierung fehlgeschlagen. Bitte Kanal und Bot-Rechte prüfen."
            self._failures[which] = 0
            return result

    async def _alert(self, guild: discord.Guild, which: str):
        now = discord.utils.utcnow()
        previous = self._last_alert.get(which)
        if previous and (now - previous).total_seconds() < DASHBOARD_EVENT_COOLDOWN_SECONDS:
            return
        channel = guild.get_channel(LOG_CHANNEL_ID)
        if not isinstance(channel, discord.TextChannel):
            return
        permissions = channel.permissions_for(guild.me)
        if not (permissions.send_messages and permissions.embed_links):
            return
        self._last_alert[which] = now
        embed = discord.Embed(
            title="❌ Kuhmuh System Fehler",
            color=discord.Color.red(),
            description=f"Das {which.upper()}-Dashboard konnte mehrfach nicht aktualisiert werden. Bitte Zielkanal und Bot-Rechte prüfen.",
        )
        embed.add_field(name="Modul", value="Dashboard")
        embed.add_field(name="Bereich", value=which.upper())
        try:
            await channel.send(
                f"<@&{DEV_ROLE_ID}>",
                embed=embed,
                allowed_mentions=discord.AllowedMentions(
                    roles=[discord.Object(id=DEV_ROLE_ID)], users=False, everyone=False
                ),
            )
        except discord.HTTPException:
            log.exception("Dashboard-Fehlermeldung nicht zugestellt")

    async def _update(
        self, guild: discord.Guild, which: str, target: discord.TextChannel | None
    ) -> str:
        config = self.config.guild(guild)
        channel_key = f"dashboard_{which}_channel_id"
        message_key = f"dashboard_{which}_message_id"
        stored = await config.all()
        channel_id = stored[channel_key]
        message_id = stored[message_key]
        if target is None and not (channel_id and message_id):
            return "⚠️ Für diesen Bereich ist kein Dashboard eingerichtet."
        source = self.bot.get_cog(SOURCES[which])
        if source is None:
            return f"⚠️ {SOURCES[which]} ist nicht geladen."
        old_channel = guild.get_channel(int(channel_id)) if channel_id else None
        channel = target or old_channel
        if not isinstance(channel, discord.TextChannel):
            raise LookupError(f"Zielkanal {channel_id} nicht verfügbar")

        today = dt.datetime.now(BERLIN).date()
        items = await self._visible_searches(guild, source, today)
        embed = render_dashboard(which, items, today)
        existing = None
        if isinstance(old_channel, discord.TextChannel) and message_id:
            try:
                existing = await old_channel.fetch_message(int(message_id))
            except discord.NotFound as exc:
                if exc.code != 10008:
                    raise
        view = DashboardDMView(which)
        if existing and channel.id == channel_id:
            if (
                target
                or not existing.embeds
                or existing.embeds[0] != embed
                or not existing.components
            ):
                await existing.edit(embed=embed, view=view)
        else:
            new = await channel.send(embed=embed, view=view)
            try:
                async with config.all() as settings:
                    settings[channel_key] = channel.id
                    settings[message_key] = new.id
            except Exception:
                await new.delete()
                raise
            if existing:
                try:
                    await existing.delete()
                except discord.NotFound:
                    pass
                except discord.HTTPException:
                    log.warning("Altes Dashboard %s nicht gelöscht", message_id)
                    return (
                        "⚠️ Dashboard verschoben. Die alte Nachricht konnte nicht gelöscht werden."
                    )
        return f"✅ {which.upper()}-Dashboard aktualisiert."

    async def _visible_searches(self, guild: discord.Guild, source, today: dt.date) -> list[dict]:
        group = source.config.guild(guild)
        searches = await group.searches()
        items = []
        for key, record in searches.items():
            if not isinstance(record, dict):
                continue
            try:
                if record.get("category") == "quick":
                    if record.get("is_closed"):
                        continue
                else:
                    day = dt.date.fromisoformat(record["day_date_iso"])
                    if not 0 <= (day - today).days < 7:
                        continue
                mid = int(key)
                channel_id = int(record["channel_id"])
                item: dict = dict(record, message_id=mid, channel_id=channel_id, guild_id=guild.id)
                item["max_players"] = int(record.get("max_players") or 2)
                item["updated_at"] = int(record.get("updated_at") or 0)
                if not isinstance(item.get("participants", []), list):
                    continue
            except (TypeError, KeyError, ValueError):
                log.warning("Ungültige Gruppensuche %s übersprungen", key)
                continue
            channel = guild.get_channel(channel_id)
            if not isinstance(channel, discord.TextChannel):
                continue
            try:
                await channel.fetch_message(mid)
            except discord.NotFound as exc:
                if exc.code == 10008:
                    await self._mark_missing(group, key, record, True)
                continue
            except discord.HTTPException:
                # Eine Störung oder fehlende Rechte belegen keine Löschung.
                continue
            if record.get("missing_since") or record.get("missing_logged"):
                await self._mark_missing(group, key, record, False)
            item["channel_name"] = channel.name
            items.append(item)
        return items

    @staticmethod
    async def _mark_missing(group, key: str, record: dict, missing: bool):
        # Seit der Discord-Abfrage können sich Anmeldungen geändert haben.
        async with group.searches() as searches:
            if searches.get(key) != record:
                return
            current = searches[key]
            if not missing:
                current.pop("missing_since", None)
                current.pop("missing_logged", None)
                return
            now = int(discord.utils.utcnow().timestamp())
            since = current.get("missing_since")
            if not isinstance(since, int) or since <= 0:
                current.update(missing_since=now, missing_logged=True)
            elif now - since >= MISSING_POST_CLEANUP_MINUTES * 60:
                del searches[key]
                log.info("Gelöschte Gruppensuche %s aus der Übersicht entfernt", key)
