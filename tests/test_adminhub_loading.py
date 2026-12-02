import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import adminhub


class AdminHubLoadingTests(unittest.IsolatedAsyncioTestCase):
    async def test_setup_registers_cogs_loaded_before_adminhub(self):
        panel = object()
        loaded_cog = SimpleNamespace(
            ADMIN_HUB_ENABLED=True,
            get_admin_panel=MagicMock(return_value=panel),
        )
        admin_hub = SimpleNamespace(register_panel=MagicMock())
        bot = SimpleNamespace(cogs={"KuhmuhUpdateV2": loaded_cog})

        async def add_cog(cog):
            bot.cogs["AdminHubCog"] = cog

        bot.add_cog = AsyncMock(side_effect=add_cog)

        with patch.object(adminhub, "AdminHubCog", return_value=admin_hub):
            await adminhub.setup(bot)

        loaded_cog.get_admin_panel.assert_called_once_with()
        admin_hub.register_panel.assert_called_once_with(panel)
