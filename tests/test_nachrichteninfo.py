import json
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

import discord

from nachrichteninfo.cog import NachrichtenInfo, parse_request
from nachrichteninfo.formatting import describe_message, json_attachment, split_text


class InfoTests(unittest.TestCase):
    def test_owner_command_and_inputs(self):
        self.assertEqual(NachrichtenInfo.nachrichteninfo_prefix.name, "nachrichteninfo")
        self.assertTrue(NachrichtenInfo.nachrichteninfo_prefix.requires.privilege_level)
        self.assertEqual(
            parse_request("<https://discord.com/channels/111/222/333> --json"), (222, 333, True)
        )
        self.assertEqual(parse_request("--JSON 222 333"), (222, 333, True))
        for invalid in ("0 2", "333", "--json", "https://discord.com/channels/1/2", "1 2 3"):
            self.assertIsNone(parse_request(invalid))

    def test_split_does_not_drop_text(self):
        text = "a\n\n" + "z" * 4000 + "\nEnde"
        chunks = split_text(text)
        self.assertEqual("".join(chunks), text)
        self.assertTrue(all(len(chunk) <= 1800 for chunk in chunks))

    def test_text_and_json(self):
        message = MagicMock(
            spec=discord.Message,
            id=8,
            channel=SimpleNamespace(id=123),
            author=None,
            created_at=discord.utils.utcnow(),
            edited_at=None,
            jump_url="link",
            components=[],
            embeds=[discord.Embed(title="Überblick")],
        )
        self.assertIn("Überblick", describe_message(message))
        file = json_attachment(message)
        self.assertEqual(json.load(file.fp)["embeds"][0]["title"], "Überblick")
