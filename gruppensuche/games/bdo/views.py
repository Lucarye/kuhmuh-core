from __future__ import annotations

import discord

from ...posts.views import PublicPostView
from .altar import _build_altar_values_embed
from .categories import ping_label
from .wizard import Wizard
from .wizard.modals import open_ap_form


class BdoPostView(PublicPostView):
    def add_participation_buttons(self, data: dict):
        self._button("pingparts", "Ping Teilnehmer", "📣", self._on_ping_participants, 1)
        self.add_join_leave("Ich bin dabei", "Abmelden")
        self._button(
            "reservist", "Reservist", "🟨", self._on_reservist, 0, discord.ButtonStyle.primary
        )
        if data.get("category") == "altar":
            self._button("altarvalues", "Altar-Werte", "📘", self._on_altar_values, 0)
        self._button("pingtype", ping_label(data), "🔔", self._on_ping_type, 1)
        self._button("pingwait", "Ping Reservisten", "🔔", self._on_ping_wait, 1)
        self._button("edit", "Bearbeiten", "✏️", self._on_edit, 2)

    async def _registration(self, interaction: discord.Interaction, *, reserve: bool):
        data = await self.cog._get_search(self.message_id)
        if not data or data.get("is_closed"):
            await self.cog._ephemeral_notice(
                interaction, "Diese Suche ist geschlossen oder nicht mehr vorhanden."
            )
            return
        previous = "participants" if reserve else "reservists"
        if interaction.user.id in data.get(previous, []):
            await self.cog.participation.change(
                interaction, self.message_id, "reserve" if reserve else "activate"
            )
            return
        await open_ap_form(self.cog, interaction, data, "join_reserve" if reserve else "join")

    async def _on_join(self, interaction: discord.Interaction):
        await self._registration(interaction, reserve=False)

    async def _on_reservist(self, interaction: discord.Interaction):
        await self._registration(interaction, reserve=True)

    async def _on_altar_values(self, interaction: discord.Interaction):
        data = await self.cog._get_search(self.message_id)
        if data is None:
            await self.cog._ephemeral_notice(interaction, "Diese Suche existiert nicht mehr.")
            return

        if str(data.get("category", "")).lower() != "altar":
            await self.cog._ephemeral_notice(
                interaction, "Die Altar-Wertetabelle ist nur für Altar des Blutes verfügbar."
            )
            return

        embed = _build_altar_values_embed(
            title="🩸 Gruppensuche – Altar-Werte",
        )
        await self.cog._ephemeral_notice(interaction, embed=embed, ephemeral=True)

    async def _on_ping_participants(self, interaction: discord.Interaction):
        await self.cog.notifications.ping(interaction, self.message_id, "participants")

    async def _on_ping_type(self, interaction: discord.Interaction):
        await self.cog.notifications.ping(interaction, self.message_id, "type")

    async def _on_ping_wait(self, interaction: discord.Interaction):
        await self.cog.notifications.ping(interaction, self.message_id, "wait")

    async def _on_edit(self, interaction: discord.Interaction):
        if not interaction.guild:
            return

        await Wizard(self.cog).edits.start_edit_flow(interaction, self.message_id)
