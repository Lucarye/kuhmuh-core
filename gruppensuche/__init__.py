import discord
from redbot.core import app_commands

from .base import SearchCog
from .settings import GUILD_ID, LIVE_CHANNEL_ID, ROLE_NO_DM_ID_LIVE


class Gruppensuche(SearchCog):
    no_dm_role_id = ROLE_NO_DM_ID_LIVE
    creation_channel_id = LIVE_CHANNEL_ID

    @app_commands.guilds(discord.Object(id=GUILD_ID))
    @app_commands.command(
        name="gruppensuche", description="Starte eine neue Gruppensuche (Wizard)."
    )
    async def gruppensuche_command(self, interaction: discord.Interaction) -> None:
        await self.start(interaction)


async def setup(bot):
    await bot.add_cog(Gruppensuche(bot))
