from __future__ import annotations

import asyncio
import logging

import discord
from discord import app_commands
from discord.ext.commands import Cog as DiscordCog
from redbot.core import Config, commands

from .registry import AdminAction, AdminPanel, AdminPanelRegistry, panel_for
from .views.main_menu import AdminHubView, AdminPanelView

GUILD_ID = 1198649628787212458
OWNER_ID = 359447597427064833
ADMIN_ROLE_ID = 1452050940952838214
OFFIZIER_ROLE_ID = 1198652039312453723

log = logging.getLogger("red.kuhmuh.adminhub")

DEFAULT_GUILD = {
    "panel_channel_id": None,
    "panel_message_id": None,
}


class AdminHubCog(commands.Cog):
    """Zeigt explizit freigegebene Module und delegiert Aktionen an die Cogs."""

    def __init__(self, bot) -> None:
        self.bot = bot
        self.config = Config.get_conf(self, identifier=0x4B55484D41444D31, force_registration=True)
        self.config.register_guild(**DEFAULT_GUILD)
        self.registry = AdminPanelRegistry()
        self._providers: dict[str, DiscordCog] = {}
        self._changed = asyncio.Event()
        self._post_lock = asyncio.Lock()
        self._task: asyncio.Task | None = None
        self._view: AdminHubView | None = None
        self._closed = False

    async def cog_load(self) -> None:
        self._changed.set()
        self._task = asyncio.create_task(self._refresh_loop())

    async def cog_unload(self) -> None:
        self._closed = True
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        if self._view:
            self._view.stop()

    def register_panel(self, panel: AdminPanel) -> None:
        if self.registry.get(panel.key) != panel:
            self.registry.register(panel)
            self._changed.set()

    def register_cog(self, cog: DiscordCog) -> None:
        if panel := panel_for(cog):
            self._providers[panel.key] = cog
            self.register_panel(panel)

    @commands.Cog.listener()
    async def on_cog_add(self, cog: DiscordCog) -> None:
        if self.bot.get_cog(cog.qualified_name) is cog:
            self.register_cog(cog)

    @commands.Cog.listener()
    async def on_cog_remove(self, cog: DiscordCog) -> None:
        # Bei einem Reload darf ein spätes Ereignis die neue Instanz nicht entfernen.
        for key, provider in self._providers.items():
            if provider is cog:
                del self._providers[key]
                self.registry.unregister(key)
                self._changed.set()
                return

    async def _refresh_loop(self) -> None:
        await self.bot.wait_until_red_ready()
        await self.bot.wait_until_ready()
        while True:
            await self._changed.wait()
            self._changed.clear()
            try:
                async with self._post_lock:
                    guild = self.bot.get_guild(GUILD_ID)
                    if guild is None:
                        continue
                    message = await self._stored_message(guild)
                    if message is None:
                        continue
                    view = AdminHubView(self)
                    await message.edit(embed=self.build_main_embed(), view=view)
                    self._bind_view(view, message.id)
            except Exception:
                log.exception("Gespeichertes Admin-Panel konnte nicht aktualisiert werden")

    def _bind_view(self, view: AdminHubView, message_id: int) -> None:
        if self._view:
            self._view.stop()
        self._view = view
        self.bot.add_view(view, message_id=message_id)

    async def _stored_message(self, guild: discord.Guild) -> discord.Message | None:
        settings = await self.config.guild(guild).all()
        channel_id = settings["panel_channel_id"]
        message_id = settings["panel_message_id"]
        if not channel_id or not message_id:
            return None
        channel = guild.get_channel(int(channel_id))
        if not isinstance(channel, discord.TextChannel):
            log.warning("Admin-Kanal %s nicht verfügbar", channel_id)
            return None
        try:
            return await channel.fetch_message(int(message_id))
        except discord.NotFound:
            return None

    def build_panel_view(self, key: str) -> AdminPanelView | None:
        panel = self.registry.get(key)
        if panel is None:
            return None
        return AdminPanelView(self, panel)

    async def check_access(
        self,
        interaction: discord.Interaction,
        panel: AdminPanel | None = None,
        action: AdminAction | None = None,
    ) -> bool:
        provider = self._providers.get(panel.key) if panel else None
        if (
            self._closed
            or (panel and self.registry.get(panel.key) is not panel)
            or (provider and self.bot.get_cog(provider.qualified_name) is not provider)
        ):
            await interaction.response.send_message(
                "⚠️ Dieses Modul wurde neu geladen oder entfernt. Bitte öffne das Hauptmenü erneut.",
                ephemeral=True,
            )
            return False

        allowed = (
            interaction.guild_id == GUILD_ID
            and isinstance(interaction.user, discord.Member)
            and self.is_authorized(interaction.user)
            and not await self.bot.cog_disabled_in_guild(self, interaction.guild)
        )
        if allowed and provider:
            allowed = not await self.bot.cog_disabled_in_guild(provider, interaction.guild)
        for item in (panel, action):
            if allowed and item and item.required_check:
                allowed = await discord.utils.maybe_coroutine(item.required_check, interaction)
        if not allowed:
            await interaction.response.send_message(
                "❌ Dafür fehlen dir die erforderlichen Berechtigungen.", ephemeral=True
            )
        return allowed

    def is_authorized(self, user: discord.abc.User) -> bool:
        if user.id == OWNER_ID:
            return True
        role_ids = {role.id for role in getattr(user, "roles", ())}
        return bool(role_ids & {ADMIN_ROLE_ID, OFFIZIER_ROLE_ID})

    # -------------------------
    # Panel-Aufbau
    # -------------------------
    def build_main_embed(self) -> discord.Embed:
        embed = discord.Embed(
            title="KuhMuh Admin-Hub",
            description="Öffne ein Modul. Die Detailseite und Ergebnisse siehst nur du.",
            color=discord.Color.blurple(),
        )

        panels = self.registry.all()
        if not panels:
            embed.add_field(
                name="Module",
                value="Noch keine Module registriert.",
                inline=False,
            )
        else:
            lines = [f"**{panel.label}** – {panel.description}" for panel in panels]
            embed.add_field(name="Module", value="\n".join(lines), inline=False)

        embed.set_footer(text="KuhMuh Admin-Hub · V2")
        return embed

    # -------------------------
    # Slash Command
    # -------------------------
    @app_commands.guilds(discord.Object(id=GUILD_ID))
    @app_commands.command(
        name="admin", description="Postet das Kuhmuh Admin-Panel in diesen Kanal."
    )
    async def admin_command(
        self,
        interaction: discord.Interaction,
    ) -> None:
        if not await self.check_access(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        try:
            async with self._post_lock:
                await self._post_panel_here(interaction)
        except discord.HTTPException:
            log.exception("Admin-Panel konnte nicht gepostet werden")
            await interaction.followup.send(
                "❌ Bitte die Kanalrechte des Bots prüfen.", ephemeral=True
            )

    async def _post_panel_here(self, interaction: discord.Interaction) -> None:
        guild = interaction.guild
        channel = interaction.channel
        if guild is None or not isinstance(channel, discord.TextChannel):
            await interaction.followup.send(
                "Bitte in einem Textkanal ausführen.",
                ephemeral=True,
            )
            return

        old_message = await self._stored_message(guild)
        view = AdminHubView(self)
        new_message = await channel.send(embed=self.build_main_embed(), view=view)
        try:
            async with self.config.guild(guild).all() as settings:
                settings.update(panel_channel_id=channel.id, panel_message_id=new_message.id)
        except Exception:
            await new_message.delete()
            raise
        self._bind_view(view, new_message.id)
        result = "✅ Admin-Panel hier neu gepostet."
        if old_message is not None and old_message.id != new_message.id:
            try:
                await old_message.delete()
            except discord.NotFound:
                pass
            except discord.HTTPException:
                result = "⚠️ Panel gepostet. Die alte Nachricht konnte nicht entfernt werden."
        await interaction.followup.send(result, ephemeral=True)
