import io
import unittest
import xml.etree.ElementTree as ET
import zipfile
from unittest.mock import MagicMock

import discord

from export.cog import ADMIN_ROLE_ID, GUILD_ID, OFFIZIER_ROLE_ID, OWNER_ID, Export
from export.rows import export_sheets
from export.workbook import build_workbook


class ExportTests(unittest.TestCase):
    def test_command_and_permissions(self):
        command = Export.export_member
        self.assertEqual((command.name, command._guild_ids), ("export", [GUILD_ID]))
        self.assertEqual([p.name for p in command.parameters], ["format"])
        cog = Export(MagicMock())
        member = MagicMock(spec=discord.Member, id=10, roles=[])
        self.assertFalse(cog._has_export_permission(member))
        for role_id in (ADMIN_ROLE_ID, OFFIZIER_ROLE_ID):
            member.roles = [discord.Object(id=role_id)]
            self.assertTrue(cog._has_export_permission(member))
        member.id = OWNER_ID
        member.roles = []
        self.assertTrue(cog._has_export_permission(member))

    def test_xlsx_preserves_discord_ids_and_handles_missing_dates(self):
        role = MagicMock(
            id=1543373634427559946,
            permissions=discord.Permissions(manage_roles=True),
            members=[],
            position=1,
            hoist=False,
            managed=True,
            mentionable=False,
        )
        role.name = "Rolle <&>"
        role.is_default.return_value = False
        guild = MagicMock(roles=[role])
        members: list[discord.Member] = [
            MagicMock(
                roles=[role],
                name="Name",
                display_name="=1+1\x01",
                joined_at=joined,
                discriminator="0",
            )
            for joined in (None, discord.utils.utcnow())
        ]
        sheets = export_sheets(guild, members)
        self.assertEqual(sheets[0][1][-1][2], "Unbekannt")
        with zipfile.ZipFile(io.BytesIO(build_workbook(sheets))) as package:
            for name in package.namelist():
                ET.fromstring(package.read(name))
            roles = ET.fromstring(package.read("xl/worksheets/sheet2.xml"))
            self.assertEqual(roles.findtext(".//{*}c[@r='B2']/{*}is/{*}t"), str(role.id))
            self.assertIn(b"=1+1", package.read("xl/worksheets/sheet1.xml"))
