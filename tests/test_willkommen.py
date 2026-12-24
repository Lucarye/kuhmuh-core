import asyncio
import copy
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from willkommen.cog import Willkommen
from willkommen.history import DEFAULT_GUILD, initialize, mark_sent, note_friend, welcome_type
from willkommen.settings import GUILD_ID, HERDENGENOSSE_ROLE_ID, MEMBER_ROLE_ID


class WelcomeTests(unittest.IsolatedAsyncioTestCase):
    def test_history(self):
        record = {}
        self.assertEqual(welcome_type(record, set()), "welcome")
        mark_sent(record, set(), "welcome", "start")
        self.assertIsNone(welcome_type(record, set()))
        for _ in range(2):
            note_friend(record)
            self.assertEqual(welcome_type(record, set()), "welcome_back")
            mark_sent(record, set(), "welcome_back", "later")
            self.assertIsNone(welcome_type(record, set()))
        self.assertEqual(record["welcome_count"], 3)
        self.assertEqual(record["first_welcome_at"], "start")

    def test_initialization_is_idempotent(self):
        users = {}
        members = [
            SimpleNamespace(id=1, roles=[SimpleNamespace(id=HERDENGENOSSE_ROLE_ID)]),
            SimpleNamespace(id=2, roles=[SimpleNamespace(id=MEMBER_ROLE_ID)]),
        ]
        for _ in range(2):
            initialize(users, members, "test")
        self.assertEqual(users["1"]["member_history"]["friend_status_count"], 1)
        self.assertIsNone(welcome_type(users["2"], set()))

    async def test_parallel_events_keep_history_and_ignore_failed_send(self):
        settings = copy.deepcopy(DEFAULT_GUILD)
        with patch("willkommen.cog.Config.get_conf") as config:
            cog = Willkommen(MagicMock())
        config.assert_called_once_with(cog, identifier=0x4B55484D554857, force_registration=True)
        guild = config.return_value.guild.return_value
        guild.all = AsyncMock(side_effect=lambda: copy.deepcopy(settings))
        guild.set = AsyncMock(side_effect=settings.update)

        async def send(member, kind, settings):
            await asyncio.sleep(0)
            return {"last_welcome_text": "Test"} if member.id != 3 else None

        cog._send_welcome = AsyncMock(side_effect=send)
        before = MagicMock(roles=[])
        await asyncio.gather(
            *(
                cog.on_member_update(
                    before,
                    MagicMock(
                        id=uid,
                        roles=[SimpleNamespace(id=MEMBER_ROLE_ID)],
                        guild=SimpleNamespace(id=GUILD_ID),
                    ),
                )
                for uid in (1, 2, 1, 3)
            )
        )
        self.assertEqual(cog._send_welcome.await_count, 3)
        self.assertEqual(settings["welcome_users"]["1"]["welcome_count"], 1)
        self.assertEqual(settings["welcome_users"]["2"]["welcome_count"], 1)
        self.assertNotIn("welcome_count", settings["welcome_users"]["3"])
