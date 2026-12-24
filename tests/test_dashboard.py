import datetime as dt
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import discord

from gruppenübersicht.cog import Gruppenübersicht, _can_post_dashboard, _can_refresh_dashboard
from gruppenübersicht.rendering import render_dashboard, run_count, section
from gruppenübersicht.settings import ADMIN_ROLE_ID, GUILD_ID, OFFIZIER_ROLE_ID
from gruppenübersicht.views import DashboardDMView


class DashboardTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        with patch("gruppenübersicht.cog.Config.get_conf") as config:
            self.cog = Gruppenübersicht(MagicMock())
        self.group = config.return_value.guild.return_value
        self.guild = MagicMock(id=GUILD_ID)
        self.group.all = AsyncMock(
            return_value={"dashboard_test_channel_id": 22, "dashboard_test_message_id": 33}
        )

    def test_rendering_and_limits(self):
        day = dt.date(2026, 12, 24)
        item = dict(
            day_date_iso=day.isoformat(), category="altar", guild_id=1, channel_id=2, message_id=3
        )
        text = (
            render_dashboard(
                "live", [item, dict(item, is_closed=True), dict(item, participants=[1, 2])], day
            ).description
            or ""
        )
        self.assertEqual(text.count("### "), 7)
        self.assertLess(text.index("**Offen"), text.index("**Voll"))
        self.assertLess(text.index("**Voll"), text.index("**Geschlossen"))
        self.assertLessEqual(
            len(render_dashboard("live", [item] * 300, day).description or ""), 4096
        )
        self.assertEqual(
            section(dict(category="spots", spot_key="olun", olun_tier="d2")), "dehkia2"
        )
        self.assertEqual(run_count(dict(atoraxxion_run="complete_run")), 4)

    async def test_undated_groups_use_original_link_and_hide_closed_posts(self):
        source = MagicMock()
        day = dt.date(2026, 12, 24)
        record = dict(channel_id=2, category="quick", title="Test", template_label="**Spiel**")
        source.config.guild.return_value.searches = AsyncMock(
            return_value={
                "3": record,
                "4": dict(record, is_closed=True),
                "5": dict(channel_id=2, category="altar", day_date_iso=day.isoformat()),
            }
        )
        channel = MagicMock(spec=discord.TextChannel, fetch_message=AsyncMock())
        channel.name = "suche"
        self.guild.get_channel.return_value = channel
        items = await self.cog._visible_searches(self.guild, source, day)
        self.assertEqual([item["message_id"] for item in items], [3, 5])
        text = render_dashboard("live", items, day).description or ""
        self.assertIn("Gruppen ohne Termin (1)", text)
        self.assertIn(r"\*\*Spiel\*\* – Test", text)
        self.assertIn(f"https://discord.com/channels/{GUILD_ID}/2/3", text)
        many = render_dashboard("live", [items[0]] * 100 + [items[1]], day).description or ""
        self.assertLessEqual(len(many), 4096)
        self.assertIn(f"https://discord.com/channels/{GUILD_ID}/2/5", many)

    async def test_roles_command_and_buttons(self):
        cmd = self.cog.dashboard_command
        self.assertEqual((cmd.name, cmd._guild_ids), ("dashboard", [GUILD_ID]))
        self.assertEqual([p.name for p in cmd.parameters], ["bereich", "aktion"])
        for role, post, refresh in [
            (0, False, False),
            (ADMIN_ROLE_ID, True, True),
            (OFFIZIER_ROLE_ID, False, True),
        ]:
            member = MagicMock(roles=[discord.Object(id=role or 1)])
            self.assertEqual(_can_post_dashboard(member), post)
            self.assertEqual(_can_refresh_dashboard(member), refresh)
        for key in ["live", "test"]:
            view = DashboardDMView(key)
            self.assertTrue(view.is_persistent())
            self.assertEqual(getattr(view.children[0], "custom_id", None), f"gsdash:dmopt:{key}")

    async def test_no_fallback_to_live(self):
        bot = MagicMock()
        bot.get_cog.side_effect = lambda name: None if name == "GruppensucheTest" else MagicMock()
        self.cog.bot = bot
        result = await self.cog._refresh_dashboard(self.guild, "test")
        bot.get_cog.assert_called_once_with("GruppensucheTest")
        self.assertIn("nicht geladen", result)

    async def test_cleanup_only_deletes_unchanged_confirmed_missing(self):
        original = {"missing_since": 1}
        searches = {"1": dict(original, participants=[2]), "2": original.copy(), "3": {}}
        group = MagicMock()
        group.searches.return_value.__aenter__.return_value = searches
        for key in ("1", "2"):
            await self.cog._mark_missing(group, key, original, True)
        self.assertEqual(set(searches), {"1", "3"})

    async def test_missing_permissions_are_not_evidence_of_deletion(self):
        source = MagicMock()
        today = dt.date.today()
        records = {"3": {"channel_id": 2, "day_date_iso": today.isoformat(), "missing_since": 1}}
        searches = AsyncMock(return_value=records)
        source.config.guild.return_value.searches = searches
        channel = MagicMock(spec=discord.TextChannel)
        channel.fetch_message = AsyncMock(side_effect=discord.Forbidden(MagicMock(status=403), ""))
        self.guild.get_channel.return_value = channel
        self.assertEqual(await self.cog._visible_searches(self.guild, source, today), [])
        searches.assert_called_once()
