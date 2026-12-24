import asyncio
import logging

import discord
from redbot.core import Config, commands
from redbot.core.bot import Red

from .history import DEFAULT_GUILD, initialize, mark_sent, note_friend, welcome_type
from .messages import build_welcome
from .settings import (
    GUILD_ID,
    HERDENGENOSSE_ROLE_ID,
    MEMBER_ROLE_ID,
    WELCOME_CHANNEL_ID,
    WELCOME_MEDIA_THREAD_ID,
)

log = logging.getLogger("red.kuhmuh.willkommen")


async def media_urls(guild: discord.Guild) -> list[str]:
    urls = []
    try:
        thread = guild.get_thread(WELCOME_MEDIA_THREAD_ID) or await guild.fetch_channel(
            WELCOME_MEDIA_THREAD_ID
        )
        if isinstance(thread, discord.Thread):
            async for message in thread.history(limit=200):
                urls.extend(a.url for a in message.attachments if a.url)
                for embed in message.embeds:
                    urls.extend(image.url for image in (embed.thumbnail, embed.image) if image.url)
    except discord.HTTPException:
        log.warning("Medien-Thread %s nicht lesbar", WELCOME_MEDIA_THREAD_ID)
    return urls


class Willkommen(commands.Cog):
    """Begrüßt Mitglieder beim erstmaligen Rollenbeitritt."""

    ADMIN_HUB_ENABLED = True

    def get_admin_panel(self):
        from .admin import build_panel

        return build_panel(self)

    def __init__(self, bot: Red):
        self.bot = bot
        self.config = Config.get_conf(self, identifier=0x4B55484D554857, force_registration=True)
        self.config.register_guild(**DEFAULT_GUILD)

        # Die letzte Nachricht und alle Nutzer teilen sich dieselbe Guild-Config.
        self._lock = asyncio.Lock()

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        if after.guild.id != GUILD_ID:
            return
        roles = {role.id for role in after.roles}
        added = roles - {role.id for role in before.roles}
        if not added.intersection({MEMBER_ROLE_ID, HERDENGENOSSE_ROLE_ID}):
            return
        async with self._lock:
            config = self.config.guild(after.guild)
            settings = await config.all()
            users = settings["welcome_users"]
            record = users.setdefault(str(after.id), {})
            record["user_id"] = after.id
            if HERDENGENOSSE_ROLE_ID in added:
                note_friend(record)
            if MEMBER_ROLE_ID in added:
                now = discord.utils.utcnow().isoformat()
                record["last_member_role_received_at"] = now
                kind = welcome_type(record, roles)
                if kind:
                    updates = await self._send_welcome(after, kind, settings)
                    if updates:
                        mark_sent(record, roles, kind, now)
                        settings.update(updates)
            await config.set(settings)

    async def _send_welcome(self, member: discord.Member, kind: str, settings: dict):
        channel = member.guild.get_channel(WELCOME_CHANNEL_ID)
        if not isinstance(channel, discord.abc.Messageable):
            log.warning("Begrüßungskanal %s nicht verfügbar", WELCOME_CHANNEL_ID)
            return None
        media = await media_urls(member.guild)
        embed, updates = build_welcome(member.mention, kind == "welcome_back", media, settings)
        try:
            await channel.send(
                embed=embed,
                allowed_mentions=discord.AllowedMentions(
                    users=[member], roles=False, everyone=False
                ),
            )
        except discord.HTTPException:
            log.exception("Begrüßung für %s fehlgeschlagen", member.id)
            return None
        return updates

    @commands.admin_or_permissions(manage_guild=True)
    @commands.command(name="willkommen_initialisieren")
    async def initialize_welcome_users(self, ctx: commands.Context):
        """Markiert bestehende Mitglieder, ohne eine Willkommensnachricht zu senden."""
        if ctx.guild is None or ctx.guild.id != GUILD_ID:
            await ctx.send("Dieser Befehl kann nur auf dem KuhMuh-Server ausgeführt werden.")
            return

        await ctx.send(await self.initialize_guild(ctx.guild))

    async def initialize_guild(self, guild: discord.Guild) -> str:
        await guild.chunk(cache=True)
        members = list(guild.members)
        if not members:
            return (
                "Es konnten keine Mitglieder geladen werden. "
                "Bitte den Server-Members-Intent im Discord Developer Portal und im Bot aktivieren."
            )

        async with self._lock, self.config.guild(guild).welcome_users() as users:
            counts = initialize(users, members, discord.utils.utcnow().isoformat())
        return (
            "Initialisierung abgeschlossen: "
            f"{counts['member']} Member, {counts['elevated']} höhere Rollen und "
            f"{counts['friend']} Herdengenossen markiert."
        )
