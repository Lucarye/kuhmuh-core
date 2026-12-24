import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import discord

from gruppensuche import Gruppensuche
from gruppensuche.settings import GUILD_ID, ROLE_NO_DM_ID_TEST, TEST_ROLE_ID
from gruppensuche_test import GruppensucheTest


class IsolatedTestSearch(unittest.IsolatedAsyncioTestCase):
    def test_test_cog_imports_without_live_on_sys_path(self):
        script = """
import sys,importlib.util
from pathlib import Path
root=Path(sys.argv[1])
spec=importlib.util.spec_from_file_location('gruppensuche_test',root/'gruppensuche_test'/'__init__.py')
module=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=module
spec.loader.exec_module(module)
assert 'gruppensuche' not in sys.modules
assert module.GruppensucheTest.__cog_name__=='GruppensucheTest'
"""
        subprocess.run(
            [sys.executable, "-I", "-B", "-c", script, str(Path(__file__).resolve().parents[1])],
            check=True,
            timeout=30,
        )

    async def test_parallel_command_storage_and_opt_out(self):
        bot = MagicMock()
        with patch("redbot.core.Config.get_conf", side_effect=[MagicMock(), MagicMock()]) as config:
            live = Gruppensuche(bot)
            test = GruppensucheTest(bot)
        self.assertEqual(
            [type(call.args[0]).__name__ for call in config.call_args_list],
            ["Gruppensuche", "GruppensucheTest"],
        )
        self.assertIsNot(live.config, test.config)
        self.assertFalse(getattr(test, "ADMIN_HUB_ENABLED", False))
        command = test.gs_test_command
        self.assertEqual((command.name, command._guild_ids), ("gs_test", [GUILD_ID]))
        self.assertFalse(command.parameters)
        member = MagicMock(roles=[discord.Object(id=ROLE_NO_DM_ID_TEST)])
        self.assertTrue(test.notifications.member_has_no_dm_role(member))
        self.assertFalse(live.notifications.member_has_no_dm_role(member))
        self.assertEqual(test.ping_role_override, TEST_ROLE_ID)
        self.assertIsNone(live.ping_role_override)

    async def test_saved_live_ping_role_is_overridden_in_test(self):
        channel = MagicMock(spec=discord.TextChannel, id=30, send=AsyncMock())
        user = MagicMock(guild_id=GUILD_ID)
        user.user.id = 10
        user.guild.id = GUILD_ID
        user.guild.get_channel.return_value = channel
        with patch("redbot.core.Config.get_conf"):
            test = GruppensucheTest(MagicMock())
        test._get_search = AsyncMock(
            return_value=dict(
                category="pilafe",
                owner_id=10,
                channel_id=30,
                ping_role_id=123,
                day_date_iso="2026-12-24",
            )
        )
        test._save_search = AsyncMock()
        test._ephemeral_notice = AsyncMock()
        await test.notifications.ping(user, 20, "type")
        self.assertIn(f"<@&{TEST_ROLE_ID}>", channel.send.await_args.args[0])
        self.assertNotIn("<@&123>", channel.send.await_args.args[0])
