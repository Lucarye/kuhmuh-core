import asyncio
import io
import logging
from datetime import datetime

import discord
from discord import app_commands
from redbot.core import commands
from redbot.core.bot import Red

from .rows import export_sheets
from .workbook import build_workbook

# ====== Server-spezifische IDs (aus RULEBOOK) ======
GUILD_ID = 1198649628787212458
OWNER_ID = 359447597427064833
ADMIN_ROLE_ID = 1452050940952838214
OFFIZIER_ROLE_ID = 1198652039312453723

MUHKUH_EMOJI = "<:muhkuh:1207038544510586890>"

log = logging.getLogger("red.kuhmuh.export")


class Export(commands.Cog):
    """Cog für Export der Memberliste und Rollenrechte."""

    ADMIN_HUB_ENABLED = True

    def get_admin_panel(self):
        from adminhub.registry import AdminAction, AdminCommandInfo, AdminPanel

        return AdminPanel(
            key="export",
            label="Export",
            description="Mitglieder und Rollenrechte als Excel-Datei herunterladen.",
            build_embed=lambda _: discord.Embed(
                title="Server-Export",
                description="Die XLSX-Datei enthält die Tabellen Mitglieder und Rollenrechte. Nur du erhältst die Datei.",
                color=discord.Color.blurple(),
            ),
            commands=(AdminCommandInfo("/export", "Erstellt den aktuellen Server-Export."),),
            actions=(AdminAction("xlsx", "XLSX herunterladen", "Export erstellen", self._export),),
            required_check=lambda interaction: self._has_export_permission(interaction.user),
        )

    def __init__(self, bot: Red) -> None:
        self.bot = bot

    def _has_export_permission(self, user: discord.User | discord.Member) -> bool:
        """Prüft, ob der Nutzer Export-Berechtigung hat."""
        if not isinstance(user, discord.Member):
            return False

        if user.id == OWNER_ID:
            return True

        return any(role.id in {ADMIN_ROLE_ID, OFFIZIER_ROLE_ID} for role in user.roles)

    @app_commands.guilds(discord.Object(id=GUILD_ID))
    @app_commands.command(
        name="export", description="Exportiert Mitglieder und Rollenrechte als Excel-Datei"
    )
    @app_commands.choices(
        format=[
            app_commands.Choice(name="Excel-Datei", value="xlsx"),
        ]
    )
    async def export_member(
        self,
        interaction: discord.Interaction,
        format: str = "xlsx",
    ) -> None:
        await self._export(interaction, format)

    async def _export(self, interaction: discord.Interaction, format: str = "xlsx") -> None:
        if not interaction.guild or interaction.guild.id != GUILD_ID:
            await interaction.response.send_message(
                "❌ Dieser Command ist nur in der Kuhmuh-Guild verfügbar.",
                ephemeral=True,
            )
            return

        if not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message(
                "❌ Dieser Command kann nur innerhalb des Servers verwendet werden.",
                ephemeral=True,
            )
            return

        if format != "xlsx":
            await interaction.response.send_message(
                "❌ Aktuell wird nur das Format Excel (.xlsx) unterstützt.",
                ephemeral=True,
            )
            return

        if not self._has_export_permission(interaction.user):
            await interaction.response.send_message(
                "❌ Du hast keine Berechtigung für diesen Command. "
                "Nur Admins und Offiziere können exportieren.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True, thinking=True)

        try:
            guild = interaction.guild
            members = list(guild.members)
            if not members:
                await interaction.followup.send("❌ Keine Member gefunden.", ephemeral=True)
                return

            sheets = export_sheets(guild, members)
            workbook_bytes = await asyncio.to_thread(build_workbook, sheets)

            export_file = discord.File(
                io.BytesIO(workbook_bytes),
                filename=f"server_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
            )

            embed = discord.Embed(
                title=f"{MUHKUH_EMOJI} Export erfolgreich",
                description=(
                    f"**{len(members)}** Member und **{len(guild.roles) - 1}** Rollen "
                    "wurden exportiert."
                ),
                color=discord.Color.green(),
                timestamp=datetime.now(),
            )
            embed.add_field(
                name="Tabellenblätter",
                value=("• Mitglieder\n• Rollenrechte"),
                inline=False,
            )
            embed.set_footer(text=f"Exportiert von {interaction.user.display_name}")

            await interaction.followup.send(
                embed=embed,
                file=export_file,
                ephemeral=True,
            )
        except Exception:
            log.exception("Mitgliederexport fehlgeschlagen")
            await interaction.followup.send(
                "❌ Der Export ist fehlgeschlagen. Bitte die Bot-Konsole prüfen.",
                ephemeral=True,
            )
