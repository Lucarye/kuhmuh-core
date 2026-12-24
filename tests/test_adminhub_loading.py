import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import adminhub
from adminhub.registry import AdminPanel


class AdminHubLoadingTests(unittest.IsolatedAsyncioTestCase):
    async def test_setup_registers_cogs_loaded_before_adminhub(self):
        panel = AdminPanel("example", "Test", "Testmodul", MagicMock())
        loaded = SimpleNamespace(
            ADMIN_HUB_ENABLED=True, get_admin_panel=MagicMock(return_value=panel)
        )
        skipped = SimpleNamespace(ADMIN_HUB_ENABLED=False, get_admin_panel=MagicMock())
        bot = MagicMock(cogs={"Example": loaded, "Skipped": skipped})

        async def add_cog(cog):
            bot.cogs["AdminHubCog"] = cog

        bot.add_cog = AsyncMock(side_effect=add_cog)
        with patch("redbot.core.Config.get_conf"):
            await adminhub.setup(bot)

        loaded.get_admin_panel.assert_called_once_with()
        skipped.get_admin_panel.assert_not_called()
        hub = bot.cogs["AdminHubCog"]
        self.assertEqual(hub.registry.all(), [panel])
        await hub.on_cog_remove(loaded)
        self.assertFalse(hub.registry.all())
        loaded.get_admin_panel.assert_called_once_with()
