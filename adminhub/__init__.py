from redbot.core.bot import Red
from redbot.core.utils import get_end_user_data_statement_or_raise

from .admin_cog import AdminHubCog

__red_end_user_data_statement__ = get_end_user_data_statement_or_raise(__file__)


async def setup(bot: Red) -> None:
    admin_hub = AdminHubCog(bot)
    await bot.add_cog(admin_hub)
    for cog in bot.cogs.values():
        if cog is admin_hub or not getattr(cog, "ADMIN_HUB_ENABLED", False):
            continue
        admin_hub.register_panel(cog.get_admin_panel())
