import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

import discord
from discord.ext.commands import Bot
from redbot.core import commands

from adminhub.admin_cog import ADMIN_ROLE_ID, GUILD_ID, OFFIZIER_ROLE_ID, OWNER_ID, AdminHubCog
from adminhub.registry import panel_for
from adminhub.views.main_menu import AdminHubView
from export import Export
from gruppensuche import Gruppensuche
from gruppensuche_test import GruppensucheTest
from gruppenübersicht import Gruppenübersicht
from nachrichteninfo import NachrichtenInfo
from willkommen import Willkommen


def interaction(role=ADMIN_ROLE_ID, uid=42):
    member = MagicMock(spec=discord.Member, id=uid, roles=[discord.Object(id=role)])
    event = MagicMock(guild_id=GUILD_ID, user=member, guild=MagicMock(id=GUILD_ID))
    event.response = AsyncMock()
    event.followup = AsyncMock()
    event.edit_original_response = AsyncMock()
    event.message = SimpleNamespace(author="bot", content="Menü")
    return event


def button(view, suffix):
    return next(child for child in view.children if child.custom_id.endswith(":" + suffix))


class PanelTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = MagicMock()
        self.bot.is_owner = AsyncMock(side_effect=lambda user: user.id == OWNER_ID)
        self.bot.get_context = AsyncMock(return_value=SimpleNamespace())
        self.bot.cog_disabled_in_guild = AsyncMock(return_value=False)
        self.bot.wait_until_ready = AsyncMock()
        self.bot.wait_until_red_ready = AsyncMock()
        with patch("redbot.core.Config.get_conf", side_effect=lambda *a, **kw: MagicMock()):
            self.hub = AdminHubCog(self.bot)
            self.dashboard = Gruppenübersicht(self.bot)
            self.welcome = Willkommen(self.bot)
            self.export = Export(self.bot)
            self.info = NachrichtenInfo(self.bot)
        self.addAsyncCleanup(self.hub.cog_unload)
        self.cogs = {
            c.qualified_name: c
            for c in (self.hub, self.dashboard, self.welcome, self.export, self.info)
        }
        self.bot.get_cog.side_effect = self.cogs.get
        for cog in self.cogs.values():
            await self.hub.on_cog_add(cog)
        settings = {"dashboard_live_channel_id": 22, "dashboard_test_channel_id": None}
        self.dashboard_settings = AsyncMock(return_value=settings)
        self.dashboard.config = MagicMock()
        self.dashboard.config.guild(self.bot.get_guild(GUILD_ID)).all = self.dashboard_settings
        self.menu = AdminHubView(self.hub)

    async def open_panel(self, name, event):
        await button(self.menu, name).callback(event)
        event.response.edit_message.assert_not_awaited()
        result = event.response.send_message.await_args.kwargs
        self.assertTrue(result["ephemeral"])
        self.assertIsInstance(result["embed"], discord.Embed)
        return result["view"]

    async def test_only_opted_in_modules_and_stable_admin_command(self):
        keys = {p.key for p in self.hub.registry.all()}
        self.assertEqual(keys, {"gruppenübersicht", "nachrichteninfo", "willkommen", "export"})
        for cog in (Gruppensuche, GruppensucheTest, SimpleNamespace(ADMIN_HUB_ENABLED=True)):
            self.assertIsNone(panel_for(cog))
        self.assertTrue(self.menu.is_persistent())
        cmd = self.hub.admin_command
        self.assertEqual((cmd.name, cmd._guild_ids, cmd.parameters), ("admin", [GUILD_ID], []))
        self.assertLessEqual(len(self.hub.build_main_embed().fields[0].value or ""), 1024)

    async def test_denied_before_private_data_is_read(self):
        outsider = interaction(1)
        other_guild = interaction()
        other_guild.guild_id = 1
        for user in (other_guild, outsider):
            await button(self.menu, "gruppenübersicht").callback(user)
            self.assertNotIn("view", user.response.send_message.await_args.kwargs)
        self.dashboard_settings.assert_not_awaited()

    async def test_disabled_module_and_removed_provider_are_not_usable(self):
        view = await self.open_panel("export", interaction())
        self.bot.cog_disabled_in_guild.side_effect = lambda cog, guild: cog is self.export
        denied = interaction()
        await button(view, "xlsx").callback(denied)
        denied.response.defer.assert_not_awaited()
        denied.response.send_message.assert_awaited_once()
        self.bot.cog_disabled_in_guild.side_effect = None
        del self.cogs["Export"]
        stale = interaction()
        await button(view, "xlsx").callback(stale)
        stale.response.defer.assert_not_awaited()

    async def test_private_back_navigation_and_stale_action(self):
        view = await self.open_panel("export", interaction())
        back = interaction()
        await view.children[-1].callback(back)
        main = back.response.edit_message.await_args.kwargs["view"]
        event = interaction()
        await button(main, "export").callback(event)
        event.response.edit_message.assert_awaited_once()
        del self.cogs["Export"]
        await self.hub.on_cog_remove(self.export)
        self.assertIsNone(self.hub.registry.get("export"))
        new = Export(self.bot)
        self.cogs["Export"] = new
        await self.hub.on_cog_add(new)
        await self.hub.on_cog_remove(self.export)
        self.assertIsNotNone(self.hub.registry.get("export"))
        click = interaction()
        await button(view, "xlsx").callback(click)
        click.response.defer.assert_not_awaited()
        self.assertIn("erneut", click.response.send_message.await_args.args[0])

    async def test_startup_refreshes_only_the_saved_message_and_cancels(self):
        ready = asyncio.Event()

        async def edit(**kwargs):
            ready.set()

        stored = MagicMock(id=99, edit=AsyncMock(side_effect=edit))
        channel = MagicMock(spec=discord.TextChannel, fetch_message=AsyncMock(return_value=stored))
        self.bot.get_guild.return_value.get_channel.return_value = channel
        self.hub.config.guild(self.bot.get_guild(GUILD_ID)).all = AsyncMock(
            return_value=dict(panel_channel_id=12, panel_message_id=99)
        )
        await self.hub.cog_load()
        await asyncio.wait_for(ready.wait(), 2)
        channel.fetch_message.assert_awaited_once_with(99)
        old = stored.edit.await_args.kwargs["view"]
        self.assertTrue(old.is_persistent())
        ready.clear()
        del self.cogs["Export"]
        await self.hub.on_cog_remove(self.export)
        await asyncio.wait_for(ready.wait(), 2)
        self.assertTrue(old.is_finished())
        latest = stored.edit.await_args.kwargs["view"]
        self.assertEqual(len(latest.children), 3)
        channel.send.assert_not_called()
        await self.hub.cog_unload()
        self.assertTrue(latest.is_finished())
        self.assertTrue(self.hub._task and self.hub._task.done())

    async def test_repost_keeps_old_panel_when_config_write_fails(self):
        old = MagicMock(id=5, delete=AsyncMock())
        new = MagicMock(id=6, delete=AsyncMock())
        user = interaction()
        user.channel = MagicMock(spec=discord.TextChannel, id=7, send=AsyncMock(return_value=new))
        self.hub._stored_message = AsyncMock(return_value=old)
        settings = MagicMock()
        settings.__aenter__.return_value = {}
        settings.__aexit__.side_effect = OSError("read-only")
        self.hub.config.guild(user.guild).all = MagicMock(return_value=settings)
        with self.assertRaises(OSError):
            await self.hub._post_panel_here(user)
        new.delete.assert_awaited_once()
        old.delete.assert_not_awaited()
        self.bot.add_view.assert_not_called()

    async def test_repost_saves_and_binds_the_new_panel(self):
        user = interaction()
        old = MagicMock(id=5, delete=AsyncMock())
        new = MagicMock(id=6)
        user.channel = MagicMock(spec=discord.TextChannel, id=7, send=AsyncMock(return_value=new))
        self.hub._stored_message = AsyncMock(return_value=old)
        settings = MagicMock()
        data = {}
        settings.__aenter__.return_value = data
        self.hub.config.guild(user.guild).all = MagicMock(return_value=settings)
        await self.hub._post_panel_here(user)
        self.assertEqual(data, {"panel_channel_id": 7, "panel_message_id": 6})
        self.bot.add_view.assert_called_once_with(
            user.channel.send.await_args.kwargs["view"], message_id=6
        )
        old.delete.assert_awaited_once()
        user.followup.send.assert_awaited_once()

    async def test_export_is_private_and_rechecks_role(self):
        view = await self.open_panel("export", interaction(OFFIZIER_ROLE_ID))
        denied = interaction(1)
        await button(view, "xlsx").callback(denied)
        denied.response.defer.assert_not_awaited()
        user = interaction(OFFIZIER_ROLE_ID)
        user.guild.members = [user.user]
        with (
            patch("export.cog.export_sheets", return_value=[]),
            patch("export.cog.build_workbook", return_value=b"xlsx"),
        ):
            await button(view, "xlsx").callback(user)
        user.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
        sent = user.followup.send.await_args.kwargs
        self.assertTrue(sent["ephemeral"])
        self.assertTrue(sent["file"].filename.endswith(".xlsx"))

    async def test_message_info_is_owner_only_including_modal(self):
        denied = interaction()
        await button(self.menu, "nachrichteninfo").callback(denied)
        self.assertNotIn("view", denied.response.send_message.await_args.kwargs)
        page = await self.open_panel("nachrichteninfo", interaction(uid=OWNER_ID))
        user = interaction(uid=OWNER_ID)
        await button(page, "inspect").callback(user)
        modal = user.response.send_modal.await_args.args[0]
        self.bot.fetch_channel = AsyncMock()
        await modal.on_submit(interaction())
        self.bot.fetch_channel.assert_not_awaited()
        channel = MagicMock(spec=discord.TextChannel, fetch_message=AsyncMock())
        self.bot.fetch_channel.return_value = channel
        submit = interaction(uid=OWNER_ID)
        with (
            patch.object(
                discord.ui.TextInput,
                "value",
                new_callable=PropertyMock,
                return_value="12 34 --json",
            ),
            patch("nachrichteninfo.cog.describe_message", return_value="test"),
            patch("nachrichteninfo.cog.json_attachment"),
        ):
            await modal.on_submit(submit)
        self.bot.fetch_channel.assert_awaited_once_with(12)
        channel.fetch_message.assert_awaited_once_with(34)
        self.assertEqual(submit.followup.send.await_count, 2)
        for call in submit.followup.send.await_args_list:
            self.assertTrue(call.kwargs["ephemeral"])

    async def test_welcome_uses_red_permission_rules_for_clicking_member(self):
        command = self.welcome.initialize_welcome_users
        command.cog = self.welcome
        # Red ergänzt die Berechtigungen beim Laden über Red.add_cog.
        commands.Cog.__init__(self.welcome)
        self.welcome.requires.ready_event.set()
        command.requires.ready_event.set()
        self.bot.get_prefix = AsyncMock(return_value="!")

        async def context(message):
            return await Bot.get_context(self.bot, message, cls=commands.Context)

        self.bot.get_context.side_effect = context
        self.bot.can_run = AsyncMock(return_value=True)
        self.bot.verify_permissions_hooks = AsyncMock(return_value=None)
        red_roles = self.bot._config.guild.return_value
        red_roles.admin_role = AsyncMock(return_value=[])
        red_roles.mod_role = AsyncMock(return_value=[])
        for manage in (False, True):
            with self.subTest(manage_guild=manage):
                click = interaction(OFFIZIER_ROLE_ID)
                channel = MagicMock(spec=discord.TextChannel)
                channel.permissions_for.return_value = discord.Permissions(
                    manage_guild=manage, send_messages=True, view_channel=True
                )
                click.message = SimpleNamespace(
                    content="Menü",
                    author=self.bot.user,
                    channel=channel,
                    guild=click.guild,
                    _state=MagicMock(),
                )
                await button(self.menu, "willkommen").callback(click)
                result = click.response.send_message.await_args.kwargs
                self.assertEqual("view" in result, manage)
                self.assertIs(click.message.author, self.bot.user)

    async def test_welcome_respects_red_permissions_and_explicit_confirmation(self):
        self.welcome.initialize_guild = AsyncMock(return_value="OK")
        user = interaction()
        with patch.object(
            self.welcome.initialize_welcome_users,
            "can_run",
            new_callable=AsyncMock,
            return_value=True,
        ) as allowed:
            view = await self.open_panel("willkommen", user)
            self.assertIs(self.bot.get_context.await_args.args[0].author, user.user)
            self.assertEqual(user.message.author, "bot")
            ask = interaction()
            await button(view, "initialize").callback(ask)
            confirm = ask.response.send_message.await_args.kwargs["view"]
            self.welcome.initialize_guild.assert_not_awaited()
            await confirm.children[0].callback(interaction(uid=100))
            allowed.return_value = False
            await confirm.children[0].callback(interaction())
            self.welcome.initialize_guild.assert_not_awaited()
            allowed.return_value = True
            submit = interaction()
            await confirm.children[0].callback(submit)
            await confirm.children[0].callback(interaction())
            self.welcome.initialize_guild.assert_awaited_once_with(submit.guild)
            submit.edit_original_response.assert_awaited_once_with(content="OK", view=None)

    async def test_welcome_cancel_and_unloaded_module(self):
        self.welcome.initialize_guild = AsyncMock()
        with patch.object(
            self.welcome.initialize_welcome_users,
            "can_run",
            new_callable=AsyncMock,
            return_value=True,
        ):
            view = await self.open_panel("willkommen", interaction())
            for cancel in (True, False):
                ask = interaction()
                await button(view, "initialize").callback(ask)
                confirm = ask.response.send_message.await_args.kwargs["view"]
                if cancel:
                    await confirm.children[1].callback(interaction())
                else:
                    del self.cogs["Willkommen"]
                await confirm.children[0].callback(interaction())
            self.welcome.initialize_guild.assert_not_awaited()

    async def test_dashboard_refresh_and_channel_selection(self):
        page = await self.open_panel("gruppenübersicht", interaction(OFFIZIER_ROLE_ID))
        self.dashboard._refresh_dashboard = AsyncMock(return_value="OK")
        user = interaction(OFFIZIER_ROLE_ID)
        await button(page, "test_refresh").callback(user)
        self.dashboard._refresh_dashboard.assert_awaited_once_with(user.guild, "test", None)
        denied = interaction(OFFIZIER_ROLE_ID)
        await button(page, "live_post").callback(denied)
        self.assertNotIn("view", denied.response.send_message.await_args.kwargs)
        admin = interaction()
        await button(page, "live_post").callback(admin)
        selector = admin.response.send_message.await_args.kwargs["view"].children[0]
        await selector.callback(interaction(OFFIZIER_ROLE_ID))
        self.assertEqual(self.dashboard._refresh_dashboard.await_count, 1)
        submit = interaction()
        channel = MagicMock(spec=discord.TextChannel, guild=submit.guild)
        submit.guild.get_channel.return_value = channel
        with patch.object(
            type(selector),
            "values",
            new_callable=PropertyMock,
            return_value=[discord.Object(id=77)],
        ):
            await selector.callback(submit)
        submit.guild.get_channel.assert_called_once_with(77)
        self.dashboard._refresh_dashboard.assert_awaited_with(submit.guild, "live", channel)
