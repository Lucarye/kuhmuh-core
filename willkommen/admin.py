import logging

import discord

from adminhub.permissions import can_run_prefix, check_submission
from adminhub.registry import AdminAction, AdminCommandInfo, AdminPanel

from .settings import WELCOME_CHANNEL_ID, WELCOME_MEDIA_THREAD_ID

log = logging.getLogger("red.kuhmuh.willkommen")


class ConfirmInitialization(discord.ui.View):
    def __init__(self, cog, user_id: int):
        super().__init__(timeout=60)
        self.cog = cog
        self.user_id = user_id

    @discord.ui.button(label="Historie initialisieren", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id or self.is_finished():
            await interaction.response.send_message(
                "❌ Diese Bestätigung ist ungültig.", ephemeral=True
            )
            return
        if not await check_submission(self.cog, "willkommen", interaction):
            return
        if self.is_finished() or interaction.guild is None:
            await interaction.response.send_message("⚠️ Bestätigung abgelaufen.", ephemeral=True)
            return
        self.stop()
        await interaction.response.edit_message(
            content="Die Historie wird aktualisiert …", view=None
        )
        try:
            result = await self.cog.initialize_guild(interaction.guild)
        except Exception:
            log.exception("Initialisierung der Begrüßungshistorie fehlgeschlagen")
            result = "❌ Initialisierung fehlgeschlagen. Bitte die Bot-Konsole prüfen."
        await interaction.edit_original_response(content=result, view=None)

    @discord.ui.button(label="Abbrechen", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id == self.user_id and not self.is_finished():
            self.stop()
            await interaction.response.edit_message(
                content="Initialisierung abgebrochen.", view=None
            )


def build_panel(cog) -> AdminPanel:
    async def allowed(interaction):
        return await can_run_prefix(cog.bot, cog.initialize_welcome_users, interaction)

    async def confirm(interaction):
        await interaction.response.send_message(
            "Die Begrüßungshistorie wird für alle bestehenden Mitglieder mit den relevanten Rollen aktualisiert. "
            "Es werden keine Begrüßungen gesendet. Möchtest du fortfahren?",
            view=ConfirmInitialization(cog, interaction.user.id),
            ephemeral=True,
        )

    return AdminPanel(
        key="willkommen",
        label="Willkommen",
        description="Begrüßungskanal und Mitgliederhistorie verwalten.",
        build_embed=lambda _: discord.Embed(
            title="Willkommen",
            description=f"Begrüßungskanal <#{WELCOME_CHANNEL_ID}>\nMedien-Thread <#{WELCOME_MEDIA_THREAD_ID}>\n\n"
            "Die Initialisierung markiert bestehende Mitglieder. Für den laufenden Betrieb ist sie nicht erforderlich.",
            color=discord.Color.blurple(),
        ),
        commands=(
            AdminCommandInfo(
                "[p]willkommen_initialisieren", "Markiert bestehende Mitglieder ohne Versand."
            ),
        ),
        actions=(
            AdminAction("initialize", "Initialisierung prüfen", "Bestätigung öffnen", confirm),
        ),
        required_check=allowed,
    )
