import asyncio
import datetime as dt
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

import discord
from redbot.core._drivers.json import JsonDriver

from gruppensuche import Gruppensuche
from gruppensuche.core.participation import RegistrationError, update_registration
from gruppensuche.core.timing import (
    BERLIN,
    _build_auto_close_dt,
    _build_start_dt_if_possible,
    due_action,
)
from gruppensuche.games import GAMES, game_for
from gruppensuche.games.bdo.categories import build_draft, ping_label
from gruppensuche.games.bdo.edits import apply_changes
from gruppensuche.games.bdo.helpers import _normalize_atoraxxion_runs
from gruppensuche.games.bdo.session import Step, WizardSession
from gruppensuche.games.bdo.settings import ROLE_OLUN_DEHKIA2_ID
from gruppensuche.games.bdo.wizard import Wizard
from gruppensuche.games.bdo.wizard.modals import APModal, DetailsModal, open_modal
from gruppensuche.games.menu import GameMenu
from gruppensuche.games.template import Game, SearchTemplate, catalogue
from gruppensuche.posts.rendering import build_public_embed
from gruppensuche.posts.views import ClosedPostView, PublicPostView
from gruppensuche.settings import GUILD_ID, LIVE_CHANNEL_ID, ROLE_NO_DM_ID_LIVE, TEST_ROLE_ID


def interaction(uid: int):
    result = MagicMock(guild_id=GUILD_ID, user=MagicMock(spec=discord.Member, id=uid, roles=[]))
    result.channel = MagicMock(spec=discord.TextChannel, id=LIVE_CHANNEL_ID, send=AsyncMock())
    result.permissions.send_messages = True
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
        update_registration(post, 1, "join", ap="-17", stage=4)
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
        post = {"category": "pilafe", "participants": [7], "max_players": 1}
        update_registration(post, 1, "join_reserve", ap="432")
        self.assertFalse(post.get("auto_queue"))
        update_registration(post, 1, "activate")
        self.assertEqual(post["auto_queue"], [1])
        with self.assertRaises(RegistrationError):
            update_registration(post, 1, "activate")
        self.assertEqual(post["reservists"], [1])
        post["is_closed"] = True
        for action in ("adjust", "leave", "reserve", "activate", "join"):
            with self.assertRaises(RegistrationError):
                update_registration(post, 1, action, ap="201")
        self.assertEqual(post["participants"], [7])

    def test_fifo_excludes_volunteers_and_keeps_altar_values(self):
        post = {"category": "altar", "participants": [1], "max_players": 1}
        update_registration(post, 2, "join_reserve", ap="300", stage=2)
        for uid in (3, 4, 5):
            update_registration(post, uid, "join", ap="301", stage=3)
        update_registration(post, 3, "leave")
        update_registration(post, 4, "adjust", ap="333", stage=6)
        self.assertEqual(post["auto_queue"], [4, 5])
        update_registration(post, 1, "leave")
        self.assertEqual(post["participants"], [4])
        self.assertEqual(post["participant_ap"], {"4": "333"})
        self.assertEqual(post["participant_altar_stage"], {"4": 6})
        self.assertEqual(post["reservists"], [2, 5])
        update_registration(post, 4, "reserve")
        self.assertEqual(post["participants"], [5])
        self.assertEqual(post["reservist_altar_stage"], {"2": 2, "4": 6})
        update_registration(post, 5, "leave")
        self.assertFalse(post["participants"])
        self.assertEqual(post["reservists"], [2, 4])

    def test_increase_promotes_only_still_waiting_in_join_order(self):
        post = {"category": "muhhelfer", "participants": [1, 2], "max_players": 2}
        update_registration(post, 3, "join_reserve", ap="310")
        update_registration(post, 4, "join", ap="320")
        update_registration(post, 5, "join", ap="330")
        update_registration(post, 3, "activate")
        update_registration(post, 4, "join_reserve", ap="320")
        session = WizardSession(1, GUILD_ID, category="muhhelfer", max_players=4)
        apply_changes(post, session, Step.PARTY, allow_one=False)
        self.assertEqual(post["participants"], [1, 2, 5, 3])
        self.assertEqual(post["reservists"], [4])
        self.assertEqual(post["auto_queue"], [])

    def test_template_validation(self):
        generic = GAMES["generic"]
        template = generic.templates[0]
        for slots in ("-1", "0", "1.5", "1234567", ""):
            with self.assertRaises(ValueError):
                template.draft(generic, "", "Test", slots, "")
        with self.assertRaises(ValueError):
            template.draft(generic, "", "  ", "2", "")
        with self.assertRaises(ValueError):
            catalogue(generic, generic)

    def test_bdo_template_selects_matching_live_role_and_test_override(self):
        session = WizardSession(
            2, GUILD_ID, category="spots", spot_key="olun", olun_tier="dehkia2", max_players=2
        )
        member = MagicMock(spec=discord.Member, id=2, roles=[])
        live = build_draft(member, session, None)
        self.assertEqual(live["ping_role_id"], ROLE_OLUN_DEHKIA2_ID)
        self.assertEqual(ping_label(live), "Rollen-Ping (Olun Dehkia2)")
        self.assertEqual(build_draft(member, session, TEST_ROLE_ID)["ping_role_id"], TEST_ROLE_ID)
        session.spot_key = "unbekannt"
        with self.assertRaises(ValueError):
            build_draft(member, session, None)

    def test_game_keys_take_precedence_and_legacy_categories_are_unique(self):
        self.assertIs(game_for({"category": "altar"}), GAMES["bdo"])
        self.assertIsNone(game_for({"game_key": "removed", "category": "altar"}))
        self.assertIsNone(game_for({"game_key": [], "category": "altar"}))
        conflict = Game(
            "demo", "Demo", "Test", GAMES["generic"].templates, rules=GAMES["bdo"].rules
        )
        with self.assertRaises(ValueError):
            catalogue(GAMES["bdo"], conflict)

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
        self.wizard = Wizard(self.cog)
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

    async def choose(self, menu, user, key):
        with patch.object(
            discord.ui.Select, "values", new_callable=PropertyMock, return_value=[key]
        ):
            await menu.select.callback(user)

    async def open_menu(self, user):
        user.guild = self.guild
        await self.cog.start(user)
        return user.edit_original_response.await_args.kwargs["view"]

    async def test_live_channel_checked_at_start_and_submit(self):
        user = interaction(10)
        user.channel.id = 30
        await self.cog.start(user)
        user.edit_original_response.assert_not_awaited()
        self.assertIn(str(LIVE_CHANNEL_ID), str(user.response.send_message.await_args))
        user.channel.id = LIVE_CHANNEL_ID
        menu = await self.open_menu(user)
        await self.choose(menu, user, "generic")
        form = user.response.send_modal.await_args.args[0]
        form.group_title._value = "Test"
        user.channel.id = 30
        await form.on_submit(user)
        user.channel.send.assert_not_awaited()
        self.assertFalse(menu.session.submitted)

    async def test_aborted_menu_and_foreign_session_cannot_publish(self):
        user = interaction(10)
        menu = await self.open_menu(user)
        await self.choose(menu, user, "generic")
        form = user.response.send_modal.await_args.args[0]
        form.group_title._value = "Test"
        other = interaction(11)
        other.guild = self.guild
        await form.on_submit(other)
        other.response.send_message.assert_awaited_once()
        other.channel.send.assert_not_awaited()
        await menu.cancel(user)
        await form.on_submit(user)
        user.channel.send.assert_not_awaited()
        self.assertFalse(menu.session.submitted)

    async def test_bdo_game_and_back(self):
        user = interaction(10)
        menu = await self.open_menu(user)
        self.assertTrue({"generic", "bdo"}.issubset(opt.value for opt in menu.select.options))
        await self.choose(menu, user, "bdo")
        categories = user.response.edit_message.await_args.kwargs["view"]
        self.assertEqual(
            {opt.value for opt in categories.children[0].options},
            {"muhhelfer", "spots", "pilafe", "altar", "atoraxxion"},
        )
        await categories.children[-1].callback(user)
        self.assertIsInstance(user.response.edit_message.await_args.kwargs["view"], GameMenu)

    async def test_register_additional_game_with_several_templates(self):
        game = Game(
            "demo",
            "Beispielspiel",
            "Vorlagen für den Test",
            (
                SearchTemplate("duo", "Duo", default_slots=2, max_slots=2),
                SearchTemplate("raid", "Raid", default_slots=8),
            ),
        )
        user = interaction(10)
        with patch.dict(GAMES, {game.key: game}):
            menu = await self.open_menu(user)
            self.assertIn("demo", [opt.value for opt in menu.select.options])
            await self.choose(menu, user, "demo")
            templates = user.response.edit_message.await_args.kwargs["view"]
            self.assertEqual([opt.value for opt in templates.select.options], ["duo", "raid"])
            await self.choose(templates, user, "duo")
            form = user.response.send_modal.await_args.args[0]
            self.assertEqual(form.slots.default, "2")
            self.assertIsNone(form.activity)
            with self.assertRaises(ValueError):
                form.template.draft(game, "", "Gruppe", "3", "")
            post = form.template.draft(game, "", "Gruppe", "2", "")
            self.assertEqual((post["game_key"], post["content_key"]), ("demo", "duo"))
            await templates.children[-1].callback(user)
            root = user.response.edit_message.await_args.kwargs["view"]
            self.assertIsNone(root.game)
            self.assertIn("demo", [opt.value for opt in root.select.options])

    async def test_shared_session_guard_runs_before_bdo_button(self):
        owner = interaction(10)
        menu = await self.open_menu(owner)
        await self.choose(menu, owner, "bdo")
        categories = owner.response.edit_message.await_args.kwargs["view"]
        foreign_guild = interaction(10)
        foreign_guild.guild_id = 1
        for view in (menu, categories):
            self.assertTrue(await view.interaction_check(owner))
            self.assertFalse(await view.interaction_check(foreign_guild))
            self.assertFalse(await view.interaction_check(interaction(99)))
        other = interaction(99)
        other.data = {}
        await categories._scheduled_task(categories.children[-1], other)
        other.response.edit_message.assert_not_awaited()
        other.response.send_message.assert_awaited_once()

    async def test_disabled_game_does_not_replace_or_modify_saved_posts(self):
        original = await self.store.searches()
        with patch.dict(GAMES, {"generic": GAMES["generic"]}, clear=True):
            await self.cog.posts.register_all_persistent_views()
            self.assertNotIn(20, self.cog._views)
            self.assertIsNone(await self.cog._get_search(20))
            await self.cog.notifications.process_due()
            self.assertEqual(await self.store.searches(), original)
        await self.cog.posts.register_all_persistent_views()
        self.assertIn(20, self.cog._views)

    async def test_bdo_edit_button_opens_own_wizard(self):
        user = interaction(10)
        user.guild = self.guild
        view = self.cog.posts.make_view(20, self.data)
        button = next(
            item for item in view.children if getattr(item, "custom_id", None) == "gst:edit:20"
        )
        await button.callback(user)
        menu = user.response.send_message.await_args.kwargs["view"]
        for index, step in ((0, Step.DAY), (1, Step.PARTY), (3, Step.ALTAR_STEP)):
            await menu.children[index].callback(user)
            selected = user.response.edit_message.await_args.kwargs["view"]
            self.assertIs(selected.wizard, menu.wizard)
            self.assertEqual(selected.session.current_step, step)
        await menu.children[2].callback(user)
        self.assertIs(user.response.send_modal.await_args.args[0].wizard, menu.wizard)

    async def test_generic_form_to_persistent_post_and_queue(self):
        user = interaction(10)
        menu = await self.open_menu(user)
        await self.choose(menu, user, "generic")
        form = user.response.send_modal.await_args.args[0]
        form.activity._value = "Spiel A"
        form.group_title._value = "Heute  Abend"
        form.slots._value = "1"
        form.notes._value = "Ohne AP"

        async def edit(*, view):
            return MagicMock(components=[MagicMock(children=view.children)])

        user.channel.send.return_value = MagicMock(id=42, edit=edit)
        await form.on_submit(user)
        user.channel.send.assert_awaited_once()
        args = user.channel.send.await_args.kwargs
        self.assertIsNone(args["content"])
        self.assertEqual(args["allowed_mentions"].to_dict(), {"parse": []})
        self.assertEqual(args["embed"].title, "Heute Abend")
        self.assertIn("Spiel A", args["embed"].description)
        stored = (await self.store.searches())["42"]
        self.assertEqual(stored["owner_id"], 10)
        self.assertEqual(stored["participants"], [])
        self.assertNotIn("day_date_iso", stored)
        self.assertIsNone(due_action(stored, dt.datetime.now(BERLIN)))
        view = self.cog.posts.make_view(42, stored)
        self.assertTrue(view.is_persistent())
        self.assertEqual(
            [getattr(child, "custom_id", None) for child in view.children],
            [f"gst:{key}:42" for key in ("join", "leave", "close", "delete")],
        )
        self.cog._refresh_search = AsyncMock()
        for uid in (11, 12):
            member = interaction(uid)
            await view.children[0].callback(member)
            member.response.send_modal.assert_not_awaited()
        full = (await self.store.searches())["42"]
        self.assertEqual(full["participants"], [11])
        self.assertEqual(full["auto_queue"], [12])
        content = build_public_embed(self.guild, full).description or ""
        self.assertIn("Warteliste", content)
        self.assertNotIn("Reservisten", content)
        mixed = dict(full, participant_ap={"11": "321"}, reservist_ap={"12": "334"})
        self.assertEqual(build_public_embed(self.guild, mixed).description, content)
        await view.children[1].callback(interaction(11))
        promoted = (await self.store.searches())["42"]
        self.assertEqual(promoted["participants"], [12])
        self.assertFalse(promoted["auto_queue"])
        closed = self.cog.posts.make_view(42, dict(promoted, is_closed=True))
        self.assertEqual(
            [getattr(child, "custom_id", None) for child in closed.children],
            ["gst:open:42", "gst:delete:42"],
        )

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
                    self.assertEqual(self.wizard.resolve_next_step(session, current), step)
                    await self.wizard.send_step(user, session, step)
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
        modal = DetailsModal(self.wizard, WizardSession(10, GUILD_ID))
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
        self.assertFalse(post.get("auto_queue"))
        update_registration(post, 10, "leave")
        self.assertFalse(post["participants"])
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
                self.cog.participation.change(interaction(uid), 20, "join", ap="321")
                for uid in (11, 12)
            )
        )
        post = await self.cog._get_search(20)
        assert post
        self.assertEqual(len(post["participants"]), 2)
        self.assertEqual(len(post["participant_ap"]), 1)
        self.assertEqual(set(post["participants"] + post["auto_queue"]), {10, 11, 12})
        self.assertEqual(post["reservists"], post["auto_queue"])
        self.assertEqual(post["reservist_ap"], {str(post["auto_queue"][0]): "321"})
        await asyncio.sleep(0)
        self.assertEqual(self.cog._refresh_search.await_count, 2)
        await self.cog.participation.change(interaction(10), 20, "leave")
        saved = (await self.store.searches())["20"]
        self.assertEqual(set(saved["participants"]), {11, 12})
        self.assertFalse(saved["auto_queue"])
        self.assertFalse(saved["reservists"])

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
        self.wizard.edits.send_edit_menu = AsyncMock()
        session = WizardSession(
            10, GUILD_ID, mode="edit", edit_message_id=20, category="altar", max_players=3
        )
        await self.wizard.edits.apply(interaction(10), session, Step.PARTY)
        post = await self.cog._get_search(20)
        assert post
        self.assertEqual(post["max_players"], 3)
        self.assertEqual(post["edit_notify"]["pending"]["max_players"]["new"], "3")
        session.max_players = 2
        await self.wizard.edits.apply(interaction(11), session, Step.PARTY)
        self.assertEqual((await self.store.searches())["20"]["max_players"], 3)

    async def test_double_submission_creates_one_post_per_session(self):
        user = interaction(10)
        user.guild = self.guild
        channel = user.channel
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
                form = DetailsModal(
                    self.wizard, session, defaults={"scroll_amount": session.scroll_amount}
                )
                await asyncio.gather(form.on_submit(user), form.on_submit(user))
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
            spec=discord.TextChannel, id=LIVE_CHANNEL_ID, send=AsyncMock()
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
        modal = DetailsModal(self.wizard, session)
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
        await self.cog.participation.change(user, 20, "join", ap="310", stage=3)
        self.assertEqual((await self.store.searches())["20"]["participants"], [10])

    async def test_failed_button_setup_rolls_back_post(self):
        user = interaction(10)
        user.guild = self.guild
        channel = user.channel
        message = MagicMock(id=42, delete=AsyncMock())
        channel.send = AsyncMock(return_value=message)
        self.cog.posts.attach_view_and_verify = AsyncMock(side_effect=RuntimeError())
        with self.assertLogs("red.kuhmuh.gruppensuche", level="ERROR"):
            session = WizardSession(10, GUILD_ID, category="pilafe", max_players=3, own_ap="310")
            await DetailsModal(self.wizard, session, defaults={"scroll_amount": "5"}).on_submit(
                user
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
            "gruppensuche.posts.notifications._now_local",
            return_value=start - dt.timedelta(minutes=28),
        ):
            await self.cog.notifications.process_due()
            await self.cog.notifications.process_due()
        host.send.assert_awaited_once()
        opted_out.send.assert_not_awaited()
        with patch(
            "gruppensuche.posts.notifications._now_local", return_value=start + dt.timedelta(days=1)
        ):
            await self.cog.notifications.process_due()
        self.assertTrue((await self.store.searches())["20"]["is_closed"])
        self.cog._refresh_search.assert_awaited_once()

    async def test_relative_time_uses_fixed_reference(self):
        ref = dt.datetime(2026, 12, 24, 23, 0, tzinfo=BERLIN)
        post = dict(self.data, start_text="in 3h", created_at=int(ref.timestamp()))
        self.assertEqual(_build_start_dt_if_possible(post), ref + dt.timedelta(hours=3))
        session = WizardSession(10, GUILD_ID, mode="edit", start_text="in 30 min")
        with patch("gruppensuche.games.bdo.edits._now_local", return_value=ref):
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

    async def test_reservist_button_and_ping_are_manual(self):
        channel = MagicMock(spec=discord.TextChannel, id=30, send=AsyncMock())
        self.guild.get_channel.return_value = channel
        self.cog._refresh_search = AsyncMock()
        full = dict(self.data, participants=[10, 11])
        await self.store.searches.set({"20": full})
        view = self.cog.posts.make_view(20, full)
        for uid, index in ((12, 3), (13, 1)):
            user = interaction(uid)
            await view.children[index].callback(user)
            modal = user.response.send_modal.await_args.args[0]
            modal.ap._value = "301"
            modal.stage._value = "5"
            await modal.on_submit(user)
        saved = (await self.store.searches())["20"]
        self.assertEqual(saved["auto_queue"], [13])
        text = build_public_embed(self.guild, saved).description or ""
        self.assertIn("Warteliste · automatisches Nachrücken (1)", text)
        self.assertIn("Freiwillige Reservisten (1)", text)
        owner = interaction(10)
        owner.guild = self.guild
        await self.cog.notifications.ping(owner, 20, "wait")
        channel.send.assert_awaited_once()
        self.assertIn("<@12>", channel.send.await_args.args[0])
        self.assertNotIn("<@13>", channel.send.await_args.args[0])
        await self.cog.participation.change(interaction(11), 20, "leave")
        saved = (await self.store.searches())["20"]
        self.assertEqual(saved["participants"], [10, 13])
        self.assertEqual(saved["reservists"], [12])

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
