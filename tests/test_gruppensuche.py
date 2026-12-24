import asyncio
import datetime as dt
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, MagicMock, patch

import discord
from redbot.core._drivers.json import JsonDriver

from gruppensuche import Gruppensuche
from gruppensuche.core.timing import (
    BERLIN,
    _build_auto_close_dt,
    _build_start_dt_if_possible,
    due_action,
)
from gruppensuche.edits import apply_changes
from gruppensuche.games.bdo.helpers import _normalize_atoraxxion_runs
from gruppensuche.modals import APModal, DetailsModal, open_modal
from gruppensuche.participation import RegistrationError, update_registration
from gruppensuche.post_views import ClosedPostView, PublicPostView
from gruppensuche.rendering import build_public_embed
from gruppensuche.session import Step, WizardSession
from gruppensuche.settings import GUILD_ID, ROLE_NO_DM_ID_LIVE


def interaction(uid: int):
    result = MagicMock(guild_id=GUILD_ID, user=MagicMock(spec=discord.Member, id=uid, roles=[]))
    result.response.is_done.return_value = False
    result.response.defer = AsyncMock()
    result.response.send_message = AsyncMock()
    result.response.send_modal = AsyncMock()
    result.response.edit_message = AsyncMock()
    result.edit_original_response = AsyncMock()
    result.followup.send = AsyncMock()
    result.message.flags.ephemeral = True
    return result


class RegistrationTests(unittest.TestCase):
    def test_move_preserves_ap_and_altar_stage(self):
        post = {"category": "altar", "max_players": 2}
        update_registration(post, 1, "join", "-17", 4)
        update_registration(post, 1, "reserve")
        self.assertEqual(post["reservist_ap"], {"1": "-17"})
        self.assertEqual(post["participant_altar_stage"], {})
        update_registration(post, 1, "activate")
        self.assertEqual(post["participant_altar_stage"], {"1": 4})
        update_registration(post, 1, "leave")
        self.assertFalse(post["participants"])
        self.assertFalse(post["participant_ap"])
        self.assertFalse(post["participant_altar_stage"])

    def test_capacity_and_closed_posts(self):
        post = {"participants": [7], "max_players": 1}
        update_registration(post, 1, "join_reserve", "432")
        with self.assertRaises(RegistrationError):
            update_registration(post, 1, "activate")
        self.assertEqual(post["reservists"], [1])
        post["is_closed"] = True
        for action in ("adjust", "leave", "reserve", "activate", "join"):
            with self.assertRaises(RegistrationError):
                update_registration(post, 1, action, "201")
        self.assertEqual(post["participants"], [7])

    def test_times_and_legacy_runs(self):
        post = {"day_date_iso": "2026-12-24", "start_text": "20:30"}
        start = dt.datetime(2026, 12, 24, 20, 30, tzinfo=BERLIN)
        self.assertEqual(_build_auto_close_dt(post), start + dt.timedelta(days=1))
        self.assertEqual(due_action(post, start - dt.timedelta(minutes=30)), "remind")
        self.assertIsNone(due_action(post, start))
        self.assertEqual(due_action(post, start + dt.timedelta(days=1)), "close")
        self.assertEqual(len(_normalize_atoraxxion_runs({"atoraxxion_run": "complete_run"})), 4)
        self.assertEqual(
            _normalize_atoraxxion_runs({"atoraxxion_runs": ["orzekea", "orzekea"]}), ["orzekea"]
        )


class SearchTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)

    async def asyncSetUp(self):

        def driver(cog_name, identifier, **kwargs):
            return JsonDriver(cog_name, identifier, data_path_override=Path(self.temp.name))

        self.bot = MagicMock()
        self.guild = self.bot.get_guild.return_value
        self.guild.id = GUILD_ID
        self.guild.get_channel.return_value = None
        self.guild.get_member.return_value = None
        with patch("redbot.core.config.get_driver", side_effect=driver):
            self.cog = Gruppensuche(self.bot)
        self.addAsyncCleanup(self.cog.cog_unload)
        self.store = self.cog.config.guild_from_id(GUILD_ID)
        self.data = {
            "guild_id": GUILD_ID,
            "message_id": 20,
            "channel_id": 30,
            "day_date_iso": "2026-12-24",
            "category": "altar",
            "participants": [10],
            "owner_id": 10,
            "max_players": 2,
        }
        await self.store.searches.set({"20": self.data})

    async def test_guild_command_and_permissions(self):
        command = self.cog.gruppensuche_command
        self.assertEqual((command.name, command._guild_ids), ("gruppensuche", [GUILD_ID]))
        self.assertFalse(command.parameters)
        self.assertEqual(self.cog.config.cog_name, "Gruppensuche")
        self.assertEqual(self.cog.config.unique_identifier, "935771234123")
        member = MagicMock(roles=[discord.Object(id=ROLE_NO_DM_ID_LIVE)])
        self.assertTrue(self.cog.notifications.member_has_no_dm_role(member))
        user = interaction(10)
        await self.cog.start(user)
        user.edit_original_response.assert_awaited_once()
        user.guild_id = 1
        await self.cog.start(user)
        user.response.send_message.assert_awaited_once()
        self.assertFalse(self.cog.can_manage(user, self.data))
        self.assertTrue(self.cog.can_manage(interaction(10), self.data))
        self.assertFalse(self.cog.can_manage(interaction(11), self.data))

    async def test_all_wizard_paths_render(self):
        for category, expected in {
            "altar": [Step.DAY, Step.PARTY, Step.ALTAR_STEP],
            "muhhelfer": [Step.DIFFICULTY, Step.BOSSES, Step.DOUBLE, Step.DAY, Step.PARTY],
            "pilafe": [Step.DAY, Step.PARTY],
            "spots": [Step.SPOT, Step.OLUN_TIER, Step.DAY, Step.PARTY],
            "atoraxxion": [Step.ATORAXXION_RUNS, Step.DAY, Step.PARTY],
        }.items():
            with self.subTest(category=category):
                session = WizardSession(
                    user_id=10, guild_id=GUILD_ID, category=category, spot_key="olun", max_players=2
                )
                current = Step.START
                for step in [*expected, Step.DETAILS]:
                    user = interaction(10)
                    self.assertEqual(self.cog.wizard.resolve_next_step(session, current), step)
                    await self.cog.wizard.send_step(user, session, step)
                    if step != Step.DETAILS:
                        user.response.edit_message.assert_awaited_once()
                    else:
                        user.response.send_modal.assert_awaited_once()
                    current = step
                embed = build_public_embed(
                    self.guild, dict(self.data, category=category, reservists=list(range(300)))
                )
                self.assertLessEqual(len(embed.description or ""), 4096)
                self.assertIn("Teilnehmer", embed.description or "")

    async def test_acknowledged_modal_gets_new_button(self):
        user = interaction(10)
        modal = DetailsModal(self.cog, WizardSession(10, GUILD_ID))
        user.response.send_modal.side_effect = discord.InteractionResponded(user)
        await open_modal(user, modal)
        view = user.followup.send.await_args.kwargs["view"]
        retry = interaction(10)
        await view.children[0].callback(retry)
        retry.response.send_modal.assert_awaited_once_with(modal)

    async def test_read_and_save_legacy_post(self):
        await self.store.searches.set(
            {
                "20": dict(
                    self.data,
                    waitlist=["11"],
                    waitlist_ap={"11": "-23"},
                    waitlist_altar_stage={"11": 5},
                    custom="kept",
                )
            }
        )
        post = await self.cog._get_search(20)
        assert post
        self.assertEqual(post["reservists"], [11])
        self.assertEqual(post["reservist_ap"], {"11": "-23"})
        self.assertEqual(post["reservist_altar_stage"], {"11": 5})
        self.assertIn("waitlist", (await self.store.searches())["20"])
        update_registration(post, 11, "leave")
        await self.cog._save_search(post)
        stored = (await self.store.searches())["20"]
        self.assertNotIn("waitlist", stored)
        self.assertEqual(stored["custom"], "kept")
        self.assertEqual(stored["reservists"], [])

    async def test_concurrent_last_slot(self):
        self.cog._refresh_search = AsyncMock()
        await asyncio.gather(
            *(
                self.cog.participation.change(interaction(uid), 20, "join", "321")
                for uid in (11, 12)
            )
        )
        post = await self.cog._get_search(20)
        assert post
        self.assertEqual(len(post["participants"]), 2)
        self.assertEqual(len(post["participant_ap"]), 1)
        self.assertEqual(self.cog._refresh_search.await_count, 1)

    async def test_persistent_views_and_unload(self):
        await self.store.searches.set({"20": self.data, "21": dict(self.data, is_closed=True)})
        await self.cog.posts.register_all_persistent_views()
        live = self.cog._views[20]
        closed = self.cog._views[21]
        self.assertIsInstance(live, PublicPostView)
        self.assertIsInstance(closed, ClosedPostView)
        self.assertTrue(live.is_persistent() and closed.is_persistent())
        self.assertEqual(
            [getattr(child, "custom_id", None) for child in live.children],
            [
                f"gst:{key}:20"
                for key in (
                    "pingparts",
                    "join",
                    "leave",
                    "reservist",
                    "altarvalues",
                    "pingtype",
                    "pingwait",
                    "edit",
                    "close",
                    "delete",
                )
            ],
        )
        self.assertEqual(getattr(closed.children[0], "custom_id", None), "gst:open:21")
        self.cog.notifications.queue_edit(20)
        self.cog._dispatch_dashboard_update(GUILD_ID)
        tasks = list(self.cog._tasks)
        await self.cog.cog_unload()
        self.assertTrue(all(task.done() for task in tasks))
        self.assertTrue(live.is_finished() and closed.is_finished())

    async def test_edit_notifications_saved_with_post(self):
        self.cog._refresh_search = AsyncMock()
        self.cog.edits.send_edit_menu = AsyncMock()
        session = WizardSession(
            10, GUILD_ID, mode="edit", edit_message_id=20, category="altar", max_players=3
        )
        await self.cog.edits.apply(interaction(10), session, Step.PARTY)
        post = await self.cog._get_search(20)
        assert post
        self.assertEqual(post["max_players"], 3)
        self.assertEqual(post["edit_notify"]["pending"]["max_players"]["new"], "3")
        session.max_players = 2
        await self.cog.edits.apply(interaction(11), session, Step.PARTY)
        self.assertEqual((await self.store.searches())["20"]["max_players"], 3)

    async def test_double_submission_creates_one_post_per_session(self):
        user = interaction(10)
        user.guild = self.guild
        channel = MagicMock(spec=discord.TextChannel, id=30)
        user.channel = channel
        for index, (session, fields) in enumerate(
            (
                (
                    WizardSession(10, GUILD_ID, category="pilafe", scroll_amount="50"),
                    ("scroll_amount",),
                ),
                (
                    WizardSession(
                        10, GUILD_ID, category="spots", spot_key="olun", olun_tier="dehkia1"
                    ),
                    ("spot_key", "olun_tier"),
                ),
                (
                    WizardSession(
                        10,
                        GUILD_ID,
                        category="muhhelfer",
                        difficulty="normal",
                        boss_runs={"bari": 2},
                    ),
                    ("difficulty", "boss_runs"),
                ),
                (
                    WizardSession(10, GUILD_ID, category="atoraxxion", atoraxxion_runs=["orzekea"]),
                    ("atoraxxion_runs",),
                ),
                (
                    WizardSession(
                        10, GUILD_ID, category="altar", altar_cleared_step=4, altar_target_step=7
                    ),
                    ("altar_cleared_step", "altar_target_step"),
                ),
            )
        ):
            with self.subTest(category=session.category):

                async def edit(*, view):
                    return MagicMock(components=[MagicMock(children=view.children)])

                message = MagicMock(id=42 + index, edit=edit)
                channel.send = AsyncMock(return_value=message)
                session.max_players = 3
                session.own_ap = "310"
                session.wizard_interaction = user
                create = self.cog.posts.create_public_post_from_session
                await asyncio.gather(create(user, session), create(user, session))
                channel.send.assert_awaited_once()
                stored = (await self.store.searches())[str(message.id)]
                self.assertEqual(stored["participants"], [10])
                self.assertEqual(stored["participant_ap"], {"10": "310"})
                assert channel.send.await_args is not None
                self.assertEqual(
                    channel.send.await_args.kwargs["content"], f"<@&{stored['ping_role_id']}>"
                )
                self.assertTrue(self.cog._views[message.id].is_persistent())
                for key in fields:
                    self.assertEqual(stored[key], getattr(session, key))

    async def test_permission_lost_before_submit(self):
        wizard = interaction(10)
        wizard.guild = self.guild
        wizard.permissions.send_messages = True
        submit = interaction(10)
        submit.guild = self.guild
        submit.permissions.send_messages = False
        submit.channel = wizard.channel = MagicMock(
            spec=discord.TextChannel, id=30, send=AsyncMock()
        )
        session = WizardSession(
            10,
            GUILD_ID,
            category="spots",
            spot_key="olun",
            max_players=3,
            own_ap="310",
            wizard_interaction=wizard,
        )
        modal = DetailsModal(self.cog, session)
        await modal.on_submit(submit)
        submit.channel.send.assert_not_awaited()
        self.assertEqual(set(await self.store.searches()), {"20"})

    async def test_unauthorized_requests_do_not_ping_or_join(self):
        channel = MagicMock(spec=discord.TextChannel, id=30, send=AsyncMock())
        self.guild.get_channel.return_value = channel
        await self.store.searches.set({"20": dict(self.data, ping_role_id=567)})
        user = interaction(99)
        user.guild = self.guild
        await self.cog.notifications.ping(user, 20, "type")
        channel.send.assert_not_awaited()
        user.guild_id = 1
        await self.cog.participation.change(user, 20, "join", "310", 3)
        self.assertEqual((await self.store.searches())["20"]["participants"], [10])

    async def test_failed_button_setup_rolls_back_post(self):
        user = interaction(10)
        user.guild = self.guild
        channel = MagicMock(spec=discord.TextChannel, id=30)
        user.channel = channel
        message = MagicMock(id=42, delete=AsyncMock())
        channel.send = AsyncMock(return_value=message)
        self.cog.posts.attach_view_and_verify = AsyncMock(side_effect=RuntimeError())
        with self.assertLogs("red.kuhmuh.gruppensuche", level="ERROR"):
            await self.cog.posts.create_public_post_from_session(
                user, WizardSession(10, GUILD_ID, category="pilafe", max_players=3)
            )
        message.delete.assert_awaited_once()
        self.assertEqual(set(await self.store.searches()), {"20"})

    async def test_close_reopen_delete_and_permissions(self):
        channel = MagicMock(spec=discord.TextChannel, id=30)
        message = MagicMock(delete=AsyncMock(), edit=AsyncMock())
        channel.fetch_message = AsyncMock(return_value=message)
        self.guild.get_channel.return_value = channel
        owner = interaction(10)
        owner.guild = self.guild
        self.assertFalse(await self.cog.posts.set_closed(interaction(99), 20, closed=True))
        self.assertTrue(await self.cog.posts.set_closed(owner, 20, closed=True))
        self.assertIsInstance(self.cog._views[20], ClosedPostView)
        self.assertTrue(await self.cog.posts.set_closed(owner, 20, closed=False))
        self.assertIsInstance(self.cog._views[20], PublicPostView)
        self.assertTrue(await self.cog.posts.delete_search(owner, 20))
        self.assertIsNone(await self.cog._get_search(20))
        self.assertNotIn(20, self.cog._views)
        with self.assertRaises(LookupError):
            await self.cog._save_search(self.data)

    async def test_reminder_only_once_then_auto_close(self):
        start = dt.datetime(2026, 12, 24, 20, 0, tzinfo=BERLIN)
        opted_out = MagicMock(roles=[discord.Object(id=ROLE_NO_DM_ID_LIVE)], send=AsyncMock())
        host = MagicMock(roles=[], send=AsyncMock())
        self.guild.get_member.side_effect = {10: host, 11: opted_out}.get
        self.cog._refresh_search = AsyncMock()
        await self.store.searches.set(
            {"20": dict(self.data, participants=[10, 11], start_text="20 Uhr")}
        )
        with patch(
            "gruppensuche.notifications._now_local", return_value=start - dt.timedelta(minutes=28)
        ):
            await self.cog.notifications.process_due()
            await self.cog.notifications.process_due()
        host.send.assert_awaited_once()
        opted_out.send.assert_not_awaited()
        with patch(
            "gruppensuche.notifications._now_local", return_value=start + dt.timedelta(days=1)
        ):
            await self.cog.notifications.process_due()
        self.assertTrue((await self.store.searches())["20"]["is_closed"])
        self.cog._refresh_search.assert_awaited_once()

    async def test_relative_time_uses_fixed_reference(self):
        ref = dt.datetime(2026, 12, 24, 23, 0, tzinfo=BERLIN)
        post = dict(self.data, start_text="in 3h", created_at=int(ref.timestamp()))
        self.assertEqual(_build_start_dt_if_possible(post), ref + dt.timedelta(hours=3))
        session = WizardSession(10, GUILD_ID, mode="edit", start_text="in 30 min")
        with patch("gruppensuche.edits._now_local", return_value=ref):
            apply_changes(post, session, Step.DETAILS, allow_one=False)
        self.assertEqual(_build_start_dt_if_possible(post), ref + dt.timedelta(minutes=30))

    async def test_startup_resumes_edits_and_stops_tasks(self):
        await self.store.searches.set({"20": dict(self.data, edit_notify={"pending": {"day": {}}})})
        self.bot.wait_until_red_ready = AsyncMock()
        self.bot.wait_until_ready = AsyncMock()
        self.cog.notifications.process_due = AsyncMock()
        await self.cog.cog_load()
        await asyncio.sleep(0)
        self.assertIn(20, self.cog._views)
        self.assertIn(20, self.cog.notifications._edit_notify_tasks)
        await self.cog.cog_unload()
        self.assertFalse(self.cog._tasks)

    async def test_ap_validation_offers_retry_on_invalid_altar_stage(self):
        form = APModal(
            self.cog, 20, "join", include_stage=True, current_ap="321", current_stage="25"
        )
        user = interaction(11)
        await form.on_submit(user)
        user.response.send_message.assert_awaited_once()
        user.response.send_modal.assert_not_awaited()
        self.assertEqual((await self.store.searches())["20"]["participants"], [10])

    async def test_no_write_permission_rejects_wizard(self):
        user = interaction(10)
        user.permissions.send_messages = False
        await self.cog.start(user)
        user.response.send_message.assert_awaited_once()
        user.edit_original_response.assert_not_awaited()

    async def test_concurrent_role_ping_applies_cooldown(self):
        channel = MagicMock(spec=discord.TextChannel, id=30, send=AsyncMock())
        self.guild.get_channel.return_value = channel
        await self.store.searches.set({"20": dict(self.data, ping_role_id=567)})
        users = [interaction(10), interaction(10)]
        for user in users:
            user.guild = self.guild
        await asyncio.gather(*(self.cog.notifications.ping(user, 20, "type") for user in users))
        channel.send.assert_awaited_once()
        self.assertIn("<@&567>", channel.send.await_args.args[0])
