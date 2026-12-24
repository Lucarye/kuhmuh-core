import re

import discord
from redbot.core import commands

from .formatting import describe_message, json_attachment, split_text

MESSAGE_LINK = re.compile(
    r"<?https?://(?:(?:ptb|canary|www)\.)?discord(?:app)?\.com/channels/[0-9]{1,20}/([0-9]{1,20})/([0-9]{1,20})(?:[?#][^\s>]*)?>?"
)


def parse_request(raw: str) -> tuple[int, int, bool] | None:
    tokens = raw.split()
    args = [p for p in tokens if p.lower() != "--json"]
    value = " ".join(args)
    match = MESSAGE_LINK.fullmatch(value) or re.fullmatch(r"([0-9]{1,20}) ([0-9]{1,20})", value)
    if not match:
        return None
    channel_id, message_id = map(int, match.groups())
    if not channel_id or not message_id:
        return None
    return channel_id, message_id, len(args) != len(tokens)


class NachrichtenInfo(commands.Cog):
    """Liest Komponenten und Embeds einer Discord-Nachricht."""

    ADMIN_HUB_ENABLED = True

    def get_admin_panel(self):
        from .admin import build_panel

        return build_panel(self)

    def __init__(self, bot):
        self.bot = bot

    @commands.is_owner()
    @commands.command(name="nachrichteninfo")
    async def nachrichteninfo_prefix(self, ctx: commands.Context, *, nachricht: str):
        """Analysiert einen Nachrichtenlink oder zwei IDs. Optional --json anhängen."""
        await self.inspect_message(nachricht, ctx.send)

    async def inspect_message(self, nachricht: str, send):
        request = parse_request(nachricht)
        if request is None:
            await send("❌ Bitte einen Nachrichtenlink oder `channel_id message_id` angeben.")
            return
        channel_id, message_id, as_json = request
        try:
            channel = await self.bot.fetch_channel(channel_id)
            if not isinstance(channel, discord.abc.Messageable):
                await send("❌ In diesem Kanal gibt es keine Nachrichten.")
                return
            message = await channel.fetch_message(message_id)
        except discord.HTTPException:
            await send("⚠️ Nachricht nicht gefunden oder keine Leseberechtigung.")
            return
        chunks = split_text(describe_message(message).replace("```", "``\u200b`"))
        for index, chunk in enumerate(chunks, start=1):
            header = f"[Nachrichteninfo – Teil {index}/{len(chunks)}]"
            await send(
                f"```\n{header}\n{chunk}\n```", allowed_mentions=discord.AllowedMentions.none()
            )
        if as_json:
            await send(file=json_attachment(message))
