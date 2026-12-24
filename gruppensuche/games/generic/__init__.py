from __future__ import annotations

from typing import TYPE_CHECKING

import discord

from ...settings import WIZARD_TIMEOUT_SECONDS
from ..template import Game, SearchTemplate

if TYPE_CHECKING:
    from ..menu import GameMenu

GENERIC = Game(
    "generic",
    "Generisch",
    "Freie Suche für jedes Spiel mit automatischer Warteliste.",
    (SearchTemplate("generic_group", "Freie Gruppensuche", activity_label="Spiel oder Aktivität"),),
)


class GroupForm(discord.ui.Modal):
    """Formular für freie Suchen und Spiele ohne eigenen Assistenten."""

    def __init__(self, menu: GameMenu, game: Game, template: SearchTemplate):
        super().__init__(title=template.label[:45], timeout=WIZARD_TIMEOUT_SECONDS)
        self.menu = menu
        self.game = game
        self.template = template
        self.activity = None
        if template.activity_label:
            self.activity = discord.ui.TextInput(
                label=template.activity_label, max_length=70, required=False
            )
            self.add_item(self.activity)
        self.group_title = discord.ui.TextInput(
            label=template.title_label, placeholder=template.placeholder, max_length=150
        )
        self.slots = discord.ui.TextInput(
            label="Plätze (eigener Beitritt ist optional)",
            default=str(template.default_slots),
            max_length=6,
        )
        self.notes = discord.ui.TextInput(
            label="Hinweise", style=discord.TextStyle.paragraph, required=False, max_length=400
        )
        for field in (self.group_title, self.slots, self.notes):
            self.add_item(field)

    async def on_submit(self, interaction: discord.Interaction):
        cog = self.menu.cog
        if not await self.menu.interaction_check(interaction):
            return
        if self.menu.is_finished():
            await cog._ephemeral_notice(
                interaction, "⚠️ Diese Auswahl ist abgelaufen. Bitte starte erneut."
            )
            return
        try:
            draft = self.template.draft(
                self.game,
                self.activity.value if self.activity is not None else "",
                self.group_title.value,
                self.slots.value,
                self.notes.value,
            )
        except ValueError as exc:
            await cog._ephemeral_notice(interaction, f"❌ {exc} Bitte öffne die Auswahl erneut.")
            return
        await interaction.response.defer(ephemeral=True)
        await cog.posts.create(interaction, self.menu.session, draft=draft)
