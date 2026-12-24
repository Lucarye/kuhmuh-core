import shutil
import subprocess
import sys
import tempfile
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

    def test_generic_can_run_without_bdo_and_discovers_game_packages(self):
        # Beide Cogs in einem frischen Prozess laden, damit kein importiertes Spiel aus dem
        # Testprozess eine fehlende Datei verdeckt.
        script = """
import asyncio, sys
from unittest.mock import AsyncMock, MagicMock, patch
sys.path.insert(0,sys.argv[1])
import discord
from gruppensuche import Gruppensuche
from gruppensuche_test import GruppensucheTest
from gruppensuche.settings import GUILD_ID,LIVE_CHANNEL_ID

async def run():
    for cls in (Gruppensuche, GruppensucheTest):
        with patch('redbot.core.Config.get_conf'):
            cog = cls(MagicMock())
        assert list(cog.games) == ['generic','demo']
        member = MagicMock(spec=discord.Member, id=1)
        user = MagicMock(guild_id=GUILD_ID,user=member)
        user.guild.id = GUILD_ID
        user.guild.get_member.return_value = None
        user.channel = MagicMock(spec=discord.TextChannel,id=LIVE_CHANNEL_ID)
        user.permissions.send_messages = True
        user.response.defer = AsyncMock()
        user.edit_original_response = AsyncMock()
        store = {}
        cog.config.guild.return_value.searches.return_value.__aenter__.return_value = store
        cog._dispatch_dashboard_update = MagicMock()
        cog._refresh_search = AsyncMock()
        cog._ephemeral_notice = AsyncMock()
        async def edit(*,view):
            return MagicMock(components=[MagicMock(children=view.children)])
        for mid,game in enumerate(cog.games.values(),start=1):
            await cog.start(user)
            menu = user.edit_original_response.await_args.kwargs['view']
            draft = game.templates[0].draft(game,'','Freier Post','1','')
            user.channel.send = AsyncMock(return_value=MagicMock(id=mid,edit=edit))
            await cog.posts.create(user,menu.session,draft=draft)
            assert user.channel.send.await_args.kwargs['embed'].title == 'Freier Post'
            post = store[str(mid)]
            assert post['game_key'] == game.key
            cog._get_search = AsyncMock(return_value=post)
            cog._save_search = AsyncMock()
            view = cog._views[mid]
            for uid,index in ((1,0),(2,0),(1,1)):
                user.user.id=uid
                await view.children[index].callback(user)
            assert post['participants'] == [2] and not post['auto_queue']
            user.user.id = 1
        await cog.cog_unload()
    assert not any('.games.bdo' in m for m in sys.modules)

asyncio.run(run())
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:

            def without_extensions(folder, names):
                directory = Path(folder)
                if directory.name == "games":
                    return {
                        name for name in names if name != "generic" and (directory / name).is_dir()
                    }
                return {"__pycache__"}

            for name in ("gruppensuche", "gruppensuche_test"):
                shutil.copytree(
                    root / name,
                    Path(tmp) / name,
                    ignore=without_extensions,
                )
            demo = Path(tmp) / "gruppensuche" / "games" / "demo"
            demo.mkdir()
            (demo / "__init__.py").write_text(
                "from ..template import Game, SearchTemplate\n"
                'GAME = Game("demo","Demo","Test",(SearchTemplate("duo","Duo"),))\n',
                encoding="utf-8",
            )
            subprocess.run([sys.executable, "-I", "-B", "-c", script, tmp], check=True, timeout=35)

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
        user = MagicMock(guild_id=GUILD_ID, user=MagicMock(spec=discord.Member, id=1))
        user.channel = MagicMock(spec=discord.TextChannel, id=30)
        user.permissions.send_messages = True
        self.assertIsNotNone(live.creation_error(user))
        self.assertIsNone(test.creation_error(user))
        user.response.defer = AsyncMock()
        user.edit_original_response = AsyncMock()
        await test.start(user)
        assert user.edit_original_response.await_args is not None
        menu = user.edit_original_response.await_args.kwargs["view"]
        self.assertTrue({"generic", "bdo"}.issubset(opt.value for opt in menu.select.options))
        self.assertIs(menu.cog, test)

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
