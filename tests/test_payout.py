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


logging_package = load_module("test_logging_cog", ROOT / "logging" / "__init__.py", package=True)
activity = sys.modules["test_logging_cog.activity"]
payout = load_module("test_payout_cog", ROOT / "payout" / "payout_cog.py")


class ActivityTests(unittest.TestCase):
    def test_logging_cog_loads_under_its_real_package_name(self):
        script = """
import importlib.util
import sys
import discord, redbot.core
path = sys.argv[1]
spec = importlib.util.spec_from_file_location('logging', path, submodule_search_locations=[sys.argv[2]])
module = importlib.util.module_from_spec(spec)
sys.modules['logging'] = module
spec.loader.exec_module(module)
assert module.LoggingCog
"""
        result = subprocess.run(
            [sys.executable, "-c", script, str(ROOT / "logging" / "__init__.py"), str(ROOT / "logging")],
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
    def member(self, member_id, role_id, name="Test", *, bot=False):
        member = MagicMock(spec=discord.Member)
        member.id = member_id
        member.roles = [SimpleNamespace(id=role_id)]
        member.display_name = name
        member.bot = bot
        member.mention = f"<@{member_id}>"
        return member

    def test_roles_and_access(self):
        herd = self.member(1, 1507736781154549891)
        ordinary = self.member(2, 1507736702850961438)
        admin = self.member(3, payout.ADMIN_ROLE_ID)
        officer = self.member(4, 1198652039312453723)
        self.assertFalse(payout.eligible(herd))
        self.assertTrue(payout.eligible(ordinary))
        self.assertFalse(payout.eligible(self.member(5, 1507736702850961438, bot=True)))
        self.assertTrue(payout.authorized(SimpleNamespace(guild_id=payout.GUILD_ID, user=admin)))
        self.assertFalse(payout.authorized(SimpleNamespace(guild_id=payout.GUILD_ID, user=officer)))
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
        cog.config = SimpleNamespace(guild=lambda _: SimpleNamespace(levels=levels))
        cog.bot = SimpleNamespace(
            get_cog=lambda _: SimpleNamespace(get_activity_snapshot=AsyncMock(return_value=snapshot))
        )
        interaction = SimpleNamespace(
            guild=guild,
            response=SimpleNamespace(defer=AsyncMock()),
            edit_original_response=AsyncMock(),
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
        self.assertIn("Nachrichten 3", embed.description)
        self.assertIn("\n-# Vorher: Nachrichten 0 · Reaktionen 0 · Voice-Beitritte 2", embed.description)
        self.assertEqual(kwargs["allowed_mentions"].to_dict(), {"parse": []})
        self.assertTrue(view.previous.disabled)
        self.assertFalse(view.next.disabled)

    async def test_set_level_and_reject_incomplete_or_unlisted_member(self):
        stored = {}

        class Levels:
            async def __aenter__(self):
                return stored

            async def __aexit__(self, *_args):
                return False

        cog = object.__new__(payout.PayoutCog)
        cog.config = SimpleNamespace(guild=lambda _: SimpleNamespace(levels=Levels))
        admin = self.member(3, payout.ADMIN_ROLE_ID)
        target = self.member(7, 1507736702850961438)
        herd = self.member(8, 1507736781154549891)
        interaction = SimpleNamespace(
            guild_id=payout.GUILD_ID,
            guild=object(),
            user=admin,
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

    async def test_import_command_checks_access_and_reports_result(self):
        admin = self.member(3, payout.ADMIN_ROLE_ID)
        officer = self.member(4, 1198652039312453723)
        import_activity = AsyncMock(return_value={"reactions": 2, "voice": 3})
        cog = object.__new__(payout.PayoutCog)
        cog.bot = SimpleNamespace(
            get_cog=lambda _: SimpleNamespace(backfill_payout_activity=import_activity)
        )
        interaction = SimpleNamespace(
            guild_id=payout.GUILD_ID,
            guild=object(),
            user=officer,
            response=SimpleNamespace(send_message=AsyncMock(), defer=AsyncMock()),
            edit_original_response=AsyncMock(),
        )
        command = payout.PayoutCog.payout_import_command.callback
        await command(cog, interaction)
        import_activity.assert_not_awaited()
        interaction.user = admin
        await command(cog, interaction)
        import_activity.assert_awaited_once_with(interaction.guild)
        interaction.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
        self.assertIn("2 Reaktionen", interaction.edit_original_response.await_args.kwargs["content"])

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
        cog.config = SimpleNamespace(
            guild=lambda _: SimpleNamespace(levels=AsyncMock(return_value={}))
        )
        cog.bot = SimpleNamespace(
            get_cog=lambda _: SimpleNamespace(get_activity_snapshot=AsyncMock(return_value=snapshot))
        )
        interaction = SimpleNamespace(
            guild=SimpleNamespace(chunked=True, members=[member]),
            response=SimpleNamespace(defer=AsyncMock()),
            edit_original_response=AsyncMock(),
        )
        await cog.show_page(interaction, 0)
        description = interaction.edit_original_response.await_args.kwargs["embed"].description
        self.assertIn("aus Logs ergänzt", description)
        self.assertIn("Nachrichten nicht nacherfasst", description)
        self.assertIn("Reaktionen 2", description)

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


class HistoricalImportTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.started_at = dt.datetime(2026, 12, 2, 16, 38, tzinfo=dt.timezone.utc)
        self.now = dt.datetime(2026, 12, 2, 16, 52, tzinfo=dt.timezone.utc)
        self.data = {
            "started_at": self.started_at.isoformat(),
            "periods": {"2026-11-22": {"7": {"messages": 3, "reactions": 2, "voice": 1}}},
        }

        class Activity:
            async def __aenter__(_self):
                return self.data

            async def __aexit__(_self, *_args):
                return False

        self.message_entries = []
        self.voice_entries = []

        def channel(channel_id, entries):
            result = MagicMock(spec=discord.TextChannel)
            result.id = channel_id
            result.mention = f"<#{channel_id}>"
            result.permissions_for.return_value = SimpleNamespace(
                view_channel=True, read_message_history=True
            )

            async def history(**_kwargs):
                for entry in entries:
                    yield entry

            result.history = history
            return result

        self.channels = {
            1: channel(1, self.message_entries),
            2: channel(2, self.voice_entries),
        }
        self.guild = SimpleNamespace(
            id=payout.GUILD_ID,
            chunked=True,
            me=object(),
            members=[SimpleNamespace(id=7, bot=False), SimpleNamespace(id=8, bot=True)],
            get_channel=self.channels.get,
        )
        self.cog = object.__new__(logging_package.LoggingCog)
        self.cog.bot = SimpleNamespace(user=SimpleNamespace(id=100))
        group = SimpleNamespace(
            activity=Activity,
            channels=AsyncMock(return_value={"message": 1, "voice": 2}),
        )
        self.cog.config = SimpleNamespace(guild=lambda _: group)
        self.cog._payout_backfill_lock = asyncio.Lock()

    def entry(self, title, field_name, user_id, when, *, author_id=100):
        embed = discord.Embed(title=title, timestamp=when)
        embed.add_field(name=field_name, value=f"<@{user_id}>\nName · {user_id}")
        return SimpleNamespace(
            id=123,
            author=SimpleNamespace(id=author_id),
            embeds=[embed],
        )

    async def test_import_merges_only_old_matching_logs_once(self):
        before = self.started_at - dt.timedelta(days=1)
        period_start = activity.ANCHOR - activity.PERIOD
        self.message_entries.extend([
            self.entry("Reaktion hinzugefügt", "Nutzer", 7, before),
            self.entry("Reaktion hinzugefügt", "Nutzer", 7, period_start),
            self.entry("Reaktion hinzugefügt", "Nutzer", 7, period_start - dt.timedelta(seconds=1)),
            self.entry("Reaktion entfernt", "Nutzer", 7, before),
            self.entry("Reaktion hinzugefügt", "Nutzer", 7, self.started_at),
            self.entry("Reaktion hinzugefügt", "Nutzer", 7, before, author_id=101),
            self.entry("Reaktion hinzugefügt", "Nutzer", 99, before),
            self.entry("Reaktion hinzugefügt", "Nutzer", 8, before),
        ])
        self.voice_entries.extend([
            self.entry("Voice-Channel beigetreten", "Mitglied", 7, before),
            self.entry("Voice-Channel gewechselt", "Mitglied", 7, before),
        ])
        with patch.object(discord.utils, "utcnow", return_value=self.now):
            result = await self.cog.backfill_payout_activity(self.guild)
            with self.assertRaisesRegex(ValueError, "bereits importiert"):
                await self.cog.backfill_payout_activity(self.guild)
        self.assertEqual(result, {"reactions": 2, "voice": 1})
        self.assertEqual(
            self.data["periods"]["2026-11-22"]["7"],
            {"messages": 3, "reactions": 4, "voice": 2},
        )
        self.assertEqual(self.data["backfills"]["2026-11-22"]["until"], self.started_at.isoformat())
        self.assertNotIn("99", self.data["periods"]["2026-11-22"])

    async def test_invalid_log_or_missing_permission_never_partially_imports(self):
        before = self.started_at - dt.timedelta(days=1)
        self.message_entries.append(self.entry("Reaktion hinzugefügt", "Nutzer", 7, before))
        bad = self.entry("Voice-Channel beigetreten", "Mitglied", 7, before)
        bad.embeds[0].set_field_at(0, name="Mitglied", value="unbekannt")
        self.voice_entries.append(bad)
        with patch.object(discord.utils, "utcnow", return_value=self.now):
            with self.assertRaisesRegex(ValueError, "nichts wurde importiert"):
                await self.cog.backfill_payout_activity(self.guild)
            self.channels[2].permissions_for.return_value.read_message_history = False
            with self.assertRaisesRegex(ValueError, "nicht lesen"):
                await self.cog.backfill_payout_activity(self.guild)
        self.assertNotIn("backfills", self.data)
        self.assertEqual(self.data["periods"]["2026-11-22"]["7"]["reactions"], 2)

    async def test_live_events_during_scan_are_preserved(self):
        before = self.started_at - dt.timedelta(days=1)
        self.message_entries.append(self.entry("Reaktion hinzugefügt", "Nutzer", 7, before))
        scan_started = asyncio.Event()
        continue_scan = asyncio.Event()

        async def history(**_kwargs):
            scan_started.set()
            await continue_scan.wait()
            for entry in self.message_entries:
                yield entry

        self.channels[1].history = history
        member = MagicMock(spec=discord.Member)
        member.id = 7
        member.guild = self.guild
        member.bot = False
        member.roles = [SimpleNamespace(id=1507736702850961438)]
        with patch.object(discord.utils, "utcnow", return_value=self.now):
            task = asyncio.create_task(self.cog.backfill_payout_activity(self.guild))
            await scan_started.wait()
            await self.cog._count_activity(member, "reactions")
            continue_scan.set()
            await task
        self.assertEqual(self.data["periods"]["2026-11-22"]["7"]["reactions"], 4)

    async def test_import_after_rollover_preserves_current_period(self):
        before = self.started_at - dt.timedelta(days=1)
        self.voice_entries.append(self.entry("Voice-Channel beigetreten", "Mitglied", 7, before))
        self.data["periods"]["2026-12-06"] = {"7": {"voice": 9}}
        after_rollover = dt.datetime(2026, 12, 7, tzinfo=dt.timezone.utc)
        with patch.object(discord.utils, "utcnow", return_value=after_rollover):
            await self.cog.backfill_payout_activity(self.guild)
        self.assertEqual(self.data["periods"]["2026-12-06"]["7"]["voice"], 9)
        self.assertEqual(self.data["periods"]["2026-11-22"]["7"]["voice"], 2)

    async def test_import_rejects_expired_period(self):
        expired = dt.datetime(2026, 12, 21, tzinfo=dt.timezone.utc)
        with patch.object(discord.utils, "utcnow", return_value=expired):
            with self.assertRaisesRegex(ValueError, "nicht mehr"):
                await self.cog.backfill_payout_activity(self.guild)
        self.assertNotIn("backfills", self.data)


if __name__ == "__main__":
    unittest.main()
