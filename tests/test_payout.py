import asyncio
import datetime as dt
import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import discord

ROOT = Path(__file__).resolve().parents[1]


def load_module(name, path, *, package=False):
    kwargs = {"submodule_search_locations": [str(path.parent)]} if package else {}
    spec = importlib.util.spec_from_file_location(name, path, **kwargs)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


logging_package = load_module("kuhmuh_logging", ROOT / "kuhmuh_logging" / "__init__.py", package=True)
activity = sys.modules["kuhmuh_logging.activity"]
payout = load_module("test_payout_cog", ROOT / "payout" / "payout_cog.py")


class ActivityTests(unittest.TestCase):
    def test_logging_cog_does_not_shadow_stdlib_logging(self):
        script = """
import sys
sys.path.insert(0, sys.argv[1])
import logging
assert callable(logging.getLogger)
import importlib.util
import discord, redbot.core
path = sys.argv[2]
spec = importlib.util.spec_from_file_location('kuhmuh_logging', path, submodule_search_locations=[sys.argv[3]])
module = importlib.util.module_from_spec(spec)
sys.modules['kuhmuh_logging'] = module
spec.loader.exec_module(module)
assert module.LoggingCog
"""
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                script,
                str(ROOT),
                str(ROOT / "kuhmuh_logging" / "__init__.py"),
                str(ROOT / "kuhmuh_logging"),
            ],
            cwd=ROOT.parent,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_sunday_boundary_and_previous_period(self):
        before = dt.datetime(2026, 12, 6, 22, 58, tzinfo=dt.timezone.utc)
        after = dt.datetime(2026, 12, 6, 22, 59, tzinfo=dt.timezone.utc)
        data = {"periods": {}}
        activity.increment_activity(data, 42, "messages", before)
        activity.increment_activity(data, 42, "voice", after)
        self.assertEqual(activity.period_key(activity.period_start(before)), "2026-11-22")
        self.assertEqual(activity.period_key(activity.period_start(after)), "2026-12-06")
        self.assertEqual(data["periods"]["2026-11-22"]["42"]["messages"], 1)
        self.assertEqual(data["periods"]["2026-12-06"]["42"]["voice"], 1)

    def test_summer_time_keeps_berlin_sunday_2359(self):
        before = dt.datetime(2027, 3, 28, 21, 58, tzinfo=dt.timezone.utc)
        after = dt.datetime(2027, 3, 28, 21, 59, tzinfo=dt.timezone.utc)
        self.assertEqual(activity.period_key(activity.period_start(before)), "2027-03-14")
        start = activity.period_start(after)
        self.assertEqual(activity.period_key(start), "2027-03-28")
        self.assertEqual(start.utcoffset(), dt.timedelta(hours=2))

    def test_three_separate_counts_and_old_period_cleanup(self):
        data = {"periods": {"2026-11-08": {"42": {"messages": 9}}}}
        now = dt.datetime(2026, 12, 7, tzinfo=dt.timezone.utc)
        for kind in ("messages", "messages", "reactions", "voice"):
            activity.increment_activity(data, 42, kind, now)
        self.assertEqual(data["periods"]["2026-12-06"]["42"], {
            "messages": 2, "reactions": 1, "voice": 1,
        })
        self.assertNotIn("2026-11-08", data["periods"])
        with self.assertRaises(ValueError):
            activity.increment_activity(data, 42, "invalid", now)


class PayoutTests(unittest.IsolatedAsyncioTestCase):
    def config(self, levels=None, panel=None):
        stored_panel = {} if panel is None else panel

        class Panel:
            def __call__(self):
                return self

            def __await__(self):
                async def read():
                    return stored_panel.copy()

                return read().__await__()

            async def __aenter__(self):
                return stored_panel

            async def __aexit__(self, *_args):
                return False

        group = SimpleNamespace(levels=levels or AsyncMock(return_value={}), panel_message=Panel())
        return SimpleNamespace(guild=lambda _: group, guild_from_id=lambda _: group), stored_panel

    def member(self, member_id, role_id, name="Test", *, bot=False):
        member = MagicMock(spec=discord.Member)
        member.id = member_id
        member.roles = [SimpleNamespace(id=role_id)]
        member.display_name = name
        member.bot = bot
        member.mention = f"<@{member_id}>"
        return member

    def test_display_roles(self):
        herd = self.member(1, 1507736781154549891)
        ordinary = self.member(2, 1507736702850961438)
        self.assertFalse(payout.eligible(herd))
        self.assertTrue(payout.eligible(ordinary))
        self.assertFalse(payout.eligible(self.member(5, 1507736702850961438, bot=True)))
        self.assertIn(1507736781154549891, activity.TRACKED_ROLE_IDS)
        names = [
            self.member(10, 1507736702850961438, "Zebra"),
            self.member(11, 1507736702850961438, "Ötzi"),
            self.member(12, 1507736702850961438, "Anna"),
        ]
        self.assertEqual(
            [member.display_name for member in sorted(names, key=payout.sort_key)],
            ["Anna", "Ötzi", "Zebra"],
        )

    async def test_overview_sorted_paged_default_and_previous_counts(self):
        members = [self.member(i, 1507736702850961438, f"Name {i:02}") for i in range(12, 0, -1)]
        guild = SimpleNamespace(chunked=True, members=members)
        snapshot = {
            "start": activity.ANCHOR,
            "end": activity.ANCHOR + activity.PERIOD,
            "previous_start": activity.ANCHOR - activity.PERIOD,
            "started_at": activity.ANCHOR.isoformat(),
            "current": {"1": {"messages": 3}},
            "previous": {"1": {"voice": 2}},
        }
        levels = AsyncMock(return_value={"1": 8})
        cog = object.__new__(payout.PayoutCog)
        cog.config, _ = self.config(levels=levels)
        cog._panel_lock = asyncio.Lock()
        cog._view = None
        cog.bot = SimpleNamespace(
            get_cog=lambda _: SimpleNamespace(get_activity_snapshot=AsyncMock(return_value=snapshot))
        )
        interaction = SimpleNamespace(
            guild=guild,
            channel_id=123,
            response=SimpleNamespace(defer=AsyncMock()),
            edit_original_response=AsyncMock(return_value=SimpleNamespace(id=456)),
        )
        await cog.show_page(interaction, 0)
        kwargs = interaction.edit_original_response.await_args.kwargs
        embed = kwargs["embed"]
        view = kwargs["view"]
        interaction.response.defer.assert_awaited_once_with(thinking=True)
        self.assertIn("<@1> · **Stufe 8**", embed.description)
        self.assertIn("<@2> · **Stufe 1**", embed.description)
        self.assertLess(embed.description.index("<@1>"), embed.description.index("<@2>"))
        self.assertNotIn("<@11>", embed.description)
        self.assertIn("Aktuell: Nachrichten **3** · Reaktionen **0** · Voice-Beitritte **0**", embed.description)
        self.assertIn("\n-# Vorher: Nachrichten **0** · Reaktionen **0** · Voice-Beitritte **2**", embed.description)
        self.assertEqual(kwargs["allowed_mentions"].to_dict(), {"parse": []})
        self.assertTrue(view.previous.disabled)
        self.assertFalse(view.next.disabled)
        self.assertTrue(view.is_persistent())

    async def test_set_level_and_reject_incomplete_or_unlisted_member(self):
        stored = {}

        class Levels:
            async def __aenter__(self):
                return stored

            async def __aexit__(self, *_args):
                return False

        cog = object.__new__(payout.PayoutCog)
        cog.config = SimpleNamespace(guild=lambda _: SimpleNamespace(levels=Levels))
        caller = self.member(3, 123)
        target = self.member(7, 1507736702850961438)
        herd = self.member(8, 1507736781154549891)
        interaction = SimpleNamespace(
            guild_id=payout.GUILD_ID,
            guild=object(),
            user=caller,
            response=SimpleNamespace(send_message=AsyncMock()),
        )
        command = payout.PayoutCog.payout_command.callback
        await command(cog, interaction, target, 10)
        self.assertEqual(stored, {"7": 10})
        await command(cog, interaction, target, None)
        await command(cog, interaction, herd, 4)
        self.assertEqual(stored, {"7": 10})
        self.assertIn("gemeinsam", interaction.response.send_message.await_args_list[-2].args[0])
        self.assertIn("keine", interaction.response.send_message.await_args.args[0])
        interaction.guild_id = 999
        await command(cog, interaction, target, 4)
        self.assertEqual(stored, {"7": 10})
        self.assertIn("nur auf", interaction.response.send_message.await_args.args[0])

    async def test_buttons_allow_any_channel_user_on_the_server(self):
        view = payout.PayoutView(object.__new__(payout.PayoutCog), 0, 20)
        interaction = SimpleNamespace(
            guild_id=payout.GUILD_ID,
            user=self.member(3, 123),
            response=SimpleNamespace(send_message=AsyncMock()),
        )
        self.assertTrue(await view.interaction_check(interaction))
        interaction.guild_id = 999
        self.assertFalse(await view.interaction_check(interaction))
        interaction.response.send_message.assert_awaited_once()

    async def test_overview_without_logging_and_second_page(self):
        members = [self.member(i, 1507736702850961438, f"Name {i:02}") for i in range(12)]
        cog = object.__new__(payout.PayoutCog)
        cog.config = SimpleNamespace(
            guild=lambda _: SimpleNamespace(levels=AsyncMock(return_value={}))
        )
        cog.bot = SimpleNamespace(get_cog=lambda _: None)
        interaction = SimpleNamespace(
            guild=SimpleNamespace(chunked=True, members=members),
            response=SimpleNamespace(defer=AsyncMock()),
            edit_original_response=AsyncMock(),
        )
        view = payout.PayoutView(cog, 0, len(members))
        cog._panel_lock = asyncio.Lock()
        cog._view = view
        await view.next.callback(interaction)
        kwargs = interaction.edit_original_response.await_args.kwargs
        self.assertIn("Logging ist nicht geladen", kwargs["embed"].description)
        self.assertIn("<@10> · **Stufe 1**", kwargs["embed"].description)
        self.assertIn("<@11> · **Stufe 1**", kwargs["embed"].description)
        self.assertFalse(kwargs["view"].previous.disabled)
        self.assertTrue(kwargs["view"].next.disabled)

    async def test_overview_discloses_partial_historical_import(self):
        member = self.member(7, 1507736702850961438)
        snapshot = {
            "start": activity.ANCHOR - activity.PERIOD,
            "end": activity.ANCHOR,
            "previous_start": activity.ANCHOR - 2 * activity.PERIOD,
            "started_at": "2026-12-02T16:38:00+00:00",
            "backfill": {
                "start": (activity.ANCHOR - activity.PERIOD).isoformat(),
                "until": "2026-12-02T16:38:00+00:00",
            },
            "current": {"7": {"reactions": 2, "voice": 3}},
            "previous": {},
        }
        cog = object.__new__(payout.PayoutCog)
        cog.config, _ = self.config()
        cog._panel_lock = asyncio.Lock()
        cog._view = None
        cog.bot = SimpleNamespace(
            get_cog=lambda _: SimpleNamespace(get_activity_snapshot=AsyncMock(return_value=snapshot))
        )
        interaction = SimpleNamespace(
            guild=SimpleNamespace(chunked=True, members=[member]),
            channel_id=123,
            response=SimpleNamespace(defer=AsyncMock()),
            edit_original_response=AsyncMock(return_value=SimpleNamespace(id=456)),
        )
        await cog.show_page(interaction, 0)
        description = interaction.edit_original_response.await_args.kwargs["embed"].description
        self.assertIn("aus Logs ergänzt", description)
        self.assertIn("Nachrichten nicht nacherfasst", description)
        self.assertIn("Reaktionen **2**", description)

    async def test_restart_restores_buttons_and_the_displayed_page(self):
        cog = object.__new__(payout.PayoutCog)
        cog.config, _ = self.config(panel={"channel_id": 10, "message_id": 20})
        cog.bot = SimpleNamespace(add_view=MagicMock())
        cog._panel_lock = asyncio.Lock()
        cog._view = None
        cog.show_page = AsyncMock()
        await cog.cog_load()
        view = cog._view
        self.assertTrue(view.is_persistent())
        cog.bot.add_view.assert_called_once_with(view, message_id=20)
        embed = discord.Embed()
        embed.set_footer(text="Seite 4/10 · Ändern mit /payout Mitglied und Stufe")
        interaction = SimpleNamespace(
            message=SimpleNamespace(embeds=[embed]),
            response=SimpleNamespace(defer=AsyncMock()),
            followup=SimpleNamespace(send=AsyncMock()),
        )
        await view.next.callback(interaction)
        cog.show_page.assert_awaited_once_with(interaction, 4, view=view)
        await cog.cog_unload()
        self.assertTrue(view.is_finished())

    async def test_restored_view_dispatches_registered_button(self):
        from discord.ui.view import ViewStore

        store = ViewStore(MagicMock())
        cog = object.__new__(payout.PayoutCog)
        cog.config, _ = self.config(panel={"channel_id": 10, "message_id": 20})
        cog.bot = SimpleNamespace(
            add_view=lambda view, *, message_id: store.add_view(view, message_id)
        )
        cog._panel_lock = asyncio.Lock()
        cog._view = None
        cog.show_page = AsyncMock()
        await cog.cog_load()
        embed = discord.Embed()
        embed.set_footer(text="Seite 4/10 · Ändern mit /payout Mitglied und Stufe")
        interaction = SimpleNamespace(
            data={"component_type": 2, "custom_id": "kuhmuh:payout:next"},
            message=SimpleNamespace(id=20, embeds=[embed], interaction_metadata=None),
            guild_id=payout.GUILD_ID,
            user=self.member(3, 123),
            response=SimpleNamespace(defer=AsyncMock()),
            followup=SimpleNamespace(send=AsyncMock()),
        )
        store.dispatch_view(2, "kuhmuh:payout:next", interaction)
        await asyncio.sleep(0.01)
        interaction.response.defer.assert_awaited_once()
        cog.show_page.assert_awaited_once_with(interaction, 4, view=cog._view)
        await cog.cog_unload()

    async def test_new_overview_replaces_old_and_saves_new_reference(self):
        cog = object.__new__(payout.PayoutCog)
        cog.config, panel = self.config(panel={"channel_id": 10, "message_id": 20})
        old_message = SimpleNamespace(author=SimpleNamespace(id=1), delete=AsyncMock())
        old_channel = MagicMock(spec=discord.TextChannel)
        guild = SimpleNamespace(get_channel_or_thread=lambda _: old_channel)
        old_channel.guild = guild
        old_channel.fetch_message = AsyncMock(return_value=old_message)
        cog.bot = SimpleNamespace(user=SimpleNamespace(id=1))
        old_view = payout.PayoutView(cog, 0, 20)
        cog._view = old_view
        new_view = payout.PayoutView(cog, 0, 20)
        interaction = SimpleNamespace(
            guild=guild,
            channel_id=11,
            edit_original_response=AsyncMock(return_value=SimpleNamespace(id=21)),
            followup=SimpleNamespace(send=AsyncMock()),
        )
        await cog._replace_panel(interaction, discord.Embed(), new_view)
        old_channel.fetch_message.assert_awaited_once_with(20)
        old_message.delete.assert_awaited_once()
        self.assertEqual(panel, {"channel_id": 11, "message_id": 21})
        self.assertIs(cog._view, new_view)
        self.assertTrue(old_view.is_finished())

    async def test_concurrent_posts_leave_only_the_newest_overview(self):
        cog = object.__new__(payout.PayoutCog)
        cog.config, panel = self.config()
        cog._panel_lock = asyncio.Lock()
        cog._view = None
        cog.bot = SimpleNamespace(user=SimpleNamespace(id=1), get_cog=lambda _: None)
        old_channel = MagicMock(spec=discord.TextChannel)
        guild = SimpleNamespace(
            chunked=True,
            members=[],
            get_channel_or_thread=lambda _: old_channel,
        )
        old_channel.guild = guild
        first_message = SimpleNamespace(id=20, author=SimpleNamespace(id=1), delete=AsyncMock())
        old_channel.fetch_message = AsyncMock(return_value=first_message)
        first_started = asyncio.Event()
        finish_first = asyncio.Event()

        async def first_edit(**_kwargs):
            first_started.set()
            await finish_first.wait()
            return first_message

        first = SimpleNamespace(
            guild=guild,
            channel_id=10,
            response=SimpleNamespace(defer=AsyncMock()),
            edit_original_response=AsyncMock(side_effect=first_edit),
        )
        second = SimpleNamespace(
            guild=guild,
            channel_id=11,
            response=SimpleNamespace(defer=AsyncMock()),
            edit_original_response=AsyncMock(return_value=SimpleNamespace(id=21)),
        )
        first_post = asyncio.create_task(cog.show_page(first, 0))
        await first_started.wait()
        second_post = asyncio.create_task(cog.show_page(second, 0))
        await asyncio.sleep(0)
        second.response.defer.assert_awaited_once()
        finish_first.set()
        await asyncio.gather(first_post, second_post)
        first_message.delete.assert_awaited_once()
        self.assertEqual(panel, {"channel_id": 11, "message_id": 21})
        self.assertIs(cog._view, second.edit_original_response.await_args.kwargs["view"])

    async def test_failed_old_message_delete_rolls_back_new_overview(self):
        cog = object.__new__(payout.PayoutCog)
        cog.config, panel = self.config(panel={"channel_id": 10, "message_id": 20})
        response = SimpleNamespace(status=403, reason="Forbidden")
        old_message = SimpleNamespace(
            author=SimpleNamespace(id=1),
            delete=AsyncMock(side_effect=discord.Forbidden(response, "forbidden")),
        )
        old_channel = MagicMock(spec=discord.TextChannel)
        guild = SimpleNamespace(get_channel_or_thread=lambda _: old_channel)
        old_channel.guild = guild
        old_channel.fetch_message = AsyncMock(return_value=old_message)
        cog.bot = SimpleNamespace(user=SimpleNamespace(id=1))
        old_view = payout.PayoutView(cog, 0, 20)
        cog._view = old_view
        new_view = payout.PayoutView(cog, 0, 20)
        new_message = SimpleNamespace(id=21, delete=AsyncMock())
        interaction = SimpleNamespace(
            guild=guild,
            channel_id=11,
            edit_original_response=AsyncMock(return_value=new_message),
            followup=SimpleNamespace(send=AsyncMock()),
        )
        await cog._replace_panel(interaction, discord.Embed(), new_view)
        new_message.delete.assert_awaited_once()
        interaction.followup.send.assert_awaited_once()
        self.assertEqual(panel, {"channel_id": 10, "message_id": 20})
        self.assertIs(cog._view, old_view)
        self.assertTrue(new_view.is_finished())

    async def test_failed_panel_save_reports_error_and_removes_new_message(self):
        class Panel:
            def __call__(self):
                return self

            def __await__(self):
                async def read():
                    return {}

                return read().__await__()

            async def __aenter__(self):
                return {}

            async def __aexit__(self, *_args):
                raise OSError("Speicherfehler")

        cog = object.__new__(payout.PayoutCog)
        cog.config = SimpleNamespace(guild=lambda _: SimpleNamespace(panel_message=Panel()))
        cog._view = None
        new_view = payout.PayoutView(cog, 0, 20)
        new_message = SimpleNamespace(id=21, delete=AsyncMock())
        interaction = SimpleNamespace(
            guild=object(),
            channel_id=11,
            edit_original_response=AsyncMock(return_value=new_message),
            followup=SimpleNamespace(send=AsyncMock()),
        )
        await cog._replace_panel(interaction, discord.Embed(), new_view)
        new_message.delete.assert_awaited_once()
        self.assertIn("Speicherfehler", interaction.followup.send.await_args.args[0])
        self.assertIsNone(cog._view)
        self.assertTrue(new_view.is_finished())

    async def test_already_deleted_old_overview_can_be_replaced(self):
        cog = object.__new__(payout.PayoutCog)
        cog.config, panel = self.config(panel={"channel_id": 10, "message_id": 20})
        old_channel = MagicMock(spec=discord.TextChannel)
        guild = SimpleNamespace(get_channel_or_thread=lambda _: old_channel)
        old_channel.guild = guild
        response = SimpleNamespace(status=404, reason="Not Found")
        old_channel.fetch_message = AsyncMock(side_effect=discord.NotFound(response, "missing"))
        cog.bot = SimpleNamespace(user=SimpleNamespace(id=1))
        cog._view = payout.PayoutView(cog, 0, 20)
        new_view = payout.PayoutView(cog, 0, 20)
        interaction = SimpleNamespace(
            guild=guild,
            channel_id=11,
            edit_original_response=AsyncMock(return_value=SimpleNamespace(id=21)),
            followup=SimpleNamespace(send=AsyncMock()),
        )
        await cog._replace_panel(interaction, discord.Embed(), new_view)
        self.assertEqual(panel, {"channel_id": 11, "message_id": 21})
        self.assertIs(cog._view, new_view)

    async def test_stale_view_does_not_update_new_overview(self):
        cog = object.__new__(payout.PayoutCog)
        cog._panel_lock = asyncio.Lock()
        cog.show_page = AsyncMock()
        stale = payout.PayoutView(cog, 0, 20)
        cog._view = payout.PayoutView(cog, 0, 20)
        interaction = SimpleNamespace(
            response=SimpleNamespace(defer=AsyncMock()),
            followup=SimpleNamespace(send=AsyncMock()),
        )
        await stale.next.callback(interaction)
        cog.show_page.assert_not_awaited()
        interaction.followup.send.assert_awaited_once()

    async def test_fast_clicks_are_acknowledged_and_advance_in_order(self):
        members = [self.member(i, 1507736702850961438, f"Name {i:02}") for i in range(30)]
        cog = object.__new__(payout.PayoutCog)
        cog.config = SimpleNamespace(
            guild=lambda _: SimpleNamespace(levels=AsyncMock(return_value={}))
        )
        cog.bot = SimpleNamespace(get_cog=lambda _: None)
        guild = SimpleNamespace(chunked=True, members=members)
        first_edit_started = asyncio.Event()
        finish_first_edit = asyncio.Event()

        async def slow_edit(**_kwargs):
            first_edit_started.set()
            await finish_first_edit.wait()

        first = SimpleNamespace(
            guild=guild,
            response=SimpleNamespace(defer=AsyncMock()),
            edit_original_response=AsyncMock(side_effect=slow_edit),
        )
        second = SimpleNamespace(
            guild=guild,
            response=SimpleNamespace(defer=AsyncMock()),
            edit_original_response=AsyncMock(),
        )
        view = payout.PayoutView(cog, 0, len(members))
        cog._panel_lock = asyncio.Lock()
        cog._view = view
        first_click = asyncio.create_task(view.next.callback(first))
        await first_edit_started.wait()
        second_click = asyncio.create_task(view.next.callback(second))
        await asyncio.sleep(0)
        second.response.defer.assert_awaited_once()
        finish_first_edit.set()
        await asyncio.gather(first_click, second_click)
        first_result = first.edit_original_response.await_args.kwargs
        second_result = second.edit_original_response.await_args.kwargs
        self.assertIs(first_result["view"], view)
        self.assertIs(second_result["view"], view)
        self.assertIn("<@20> · **Stufe 1**", second_result["embed"].description)
        self.assertEqual(view.page, 2)

    async def test_failed_page_edit_does_not_advance_the_view(self):
        members = [self.member(i, 1507736702850961438, f"Name {i:02}") for i in range(20)]
        cog = object.__new__(payout.PayoutCog)
        cog.config = SimpleNamespace(
            guild=lambda _: SimpleNamespace(levels=AsyncMock(return_value={}))
        )
        cog.bot = SimpleNamespace(get_cog=lambda _: None)
        interaction = SimpleNamespace(
            guild=SimpleNamespace(chunked=True, members=members),
            response=SimpleNamespace(defer=AsyncMock()),
            edit_original_response=AsyncMock(side_effect=TimeoutError),
        )
        view = payout.PayoutView(cog, 0, len(members))
        cog._panel_lock = asyncio.Lock()
        cog._view = view
        with self.assertRaises(TimeoutError):
            await view.next.callback(interaction)
        self.assertEqual(view.page, 0)
        self.assertTrue(view.previous.disabled)
        self.assertFalse(view.next.disabled)

    async def test_logging_counts_only_eligible_non_bot_voice_joins(self):
        data = {"started_at": None, "periods": {}}

        class Activity:
            async def __aenter__(self):
                return data

            async def __aexit__(self, *_args):
                return False

        cog = object.__new__(logging_package.LoggingCog)
        cog.config = SimpleNamespace(guild=lambda _: SimpleNamespace(activity=Activity))
        member = self.member(7, 1507736781154549891)
        member.guild = SimpleNamespace(id=payout.GUILD_ID)
        bot = self.member(8, 1507736702850961438, bot=True)
        bot.guild = member.guild
        no_channel = SimpleNamespace(channel=None)
        in_channel = SimpleNamespace(channel=object())
        now = dt.datetime(2026, 12, 7, tzinfo=dt.timezone.utc)
        with patch.object(discord.utils, "utcnow", return_value=now):
            await cog._count_activity(member, "messages")
            await cog.count_voice_join(member, no_channel, in_channel)
            await cog.count_voice_join(member, in_channel, SimpleNamespace(channel=object()))
            await cog._count_activity(bot, "reactions")
        self.assertEqual(
            data["periods"]["2026-12-06"], {"7": {"messages": 1, "voice": 1}}
        )

    async def test_existing_imported_counts_and_metadata_remain_available(self):
        metadata = {
            "start": (activity.ANCHOR - activity.PERIOD).isoformat(),
            "until": "2026-12-02T16:38:00+00:00",
        }
        data = {
            "started_at": metadata["until"],
            "periods": {"2026-11-22": {"7": {"messages": 3, "reactions": 4, "voice": 2}}},
            "backfills": {"2026-11-22": metadata},
        }

        class Activity:
            async def __aenter__(self):
                return data

            async def __aexit__(self, *_args):
                return False

        cog = object.__new__(logging_package.LoggingCog)
        cog.config = SimpleNamespace(guild=lambda _: SimpleNamespace(activity=Activity))
        member = self.member(7, 1507736702850961438)
        member.guild = SimpleNamespace(id=payout.GUILD_ID)
        now = dt.datetime(2026, 12, 2, 17, tzinfo=dt.timezone.utc)
        with patch.object(discord.utils, "utcnow", return_value=now):
            await cog._count_activity(member, "reactions")
            snapshot = await cog.get_activity_snapshot(member.guild)
        self.assertEqual(snapshot["current"]["7"], {"messages": 3, "reactions": 5, "voice": 2})
        self.assertEqual(snapshot["backfill"], metadata)

    async def test_reaction_counter_and_original_logging_are_separate_listeners(self):
        listeners = logging_package.LoggingCog.__cog_listeners__
        self.assertIn(("on_raw_reaction_add", "count_reaction_add"), listeners)
        self.assertIn(("on_raw_reaction_add", "on_raw_reaction_add"), listeners)
        cog = object.__new__(logging_package.LoggingCog)
        member = self.member(7, 1507736702850961438)
        cog.bot = SimpleNamespace(get_guild=lambda _: SimpleNamespace(get_member=lambda _: member))
        cog._count_activity = AsyncMock()
        payload = SimpleNamespace(guild_id=payout.GUILD_ID, user_id=7, member=member)
        await cog.count_reaction_add(payload)
        cog._count_activity.assert_awaited_once_with(member, "reactions")


if __name__ == "__main__":
    unittest.main()
