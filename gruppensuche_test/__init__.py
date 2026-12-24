from pathlib import Path
from typing import TYPE_CHECKING

import discord
from redbot.core import app_commands

if TYPE_CHECKING:
    from gruppensuche.base import SearchCog
    from gruppensuche.settings import GUILD_ID, ROLE_NO_DM_ID_TEST, TEST_ROLE_ID
else:
    # Red lädt Cogs als einzelne Pakete, ohne das Installationsverzeichnis in sys.path.
    # Der Test-Cog nutzt denselben Quellcode in seinem eigenen Modulnamensraum.
    shared = Path(__file__).resolve().parents[1] / "gruppensuche"
    if not (shared / "base.py").is_file():
        raise ImportError(
            "Bitte gruppensuche aus kuhmuh-core im gleichen Cog-Verzeichnis installieren."
        )
    __path__.append(str(shared))
    from .base import SearchCog
    from .settings import GUILD_ID, ROLE_NO_DM_ID_TEST, TEST_ROLE_ID


class GruppensucheTest(SearchCog):
    no_dm_role_id = ROLE_NO_DM_ID_TEST
    ping_role_override = TEST_ROLE_ID

    @app_commands.guilds(discord.Object(id=GUILD_ID))
    @app_commands.command(
        name="gs_test", description="TEST: Starte eine neue Gruppensuche (Wizard)."
    )
    async def gs_test_command(self, interaction: discord.Interaction) -> None:
        await self.start(interaction)


async def setup(bot):
    await bot.add_cog(GruppensucheTest(bot))
