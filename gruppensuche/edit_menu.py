from __future__ import annotations

from typing import TYPE_CHECKING

import discord

from .categories import _default_req_for
from .core.access import _is_admin_only
from .modals import DetailsModal, open_ap_form, open_modal
from .session import Step, WizardSession
from .wizard_base import WizardBaseView
from .wizard_party import PartySizeView

if TYPE_CHECKING:
    from .base import SearchCog


class EditMenuView(WizardBaseView):
    def __init__(self, cog: SearchCog, session: WizardSession, post_data: dict):
        super().__init__(cog, session)
        self.post_data = post_data

        tag_btn = discord.ui.Button(label="Tag ändern", style=discord.ButtonStyle.secondary, row=0)
        size_btn = discord.ui.Button(
            label="Max. Teilnehmer ändern", style=discord.ButtonStyle.secondary, row=0
        )
        details_btn = discord.ui.Button(
            label="Zeiten & Notiz bearbeiten", style=discord.ButtonStyle.secondary, row=1
        )

        tag_btn.callback = self._tag
        size_btn.callback = self._size
        details_btn.callback = self._details

        ap_btn = discord.ui.Button(label="AP anpassen", style=discord.ButtonStyle.secondary, row=0)
        ap_btn.callback = self.edit_ap

        self.add_item(tag_btn)
        self.add_item(size_btn)
        self.add_item(details_btn)

        if str(post_data.get("category", "")).lower() == "atoraxxion":
            dungeons_btn = discord.ui.Button(
                label="Dungeons bearbeiten", style=discord.ButtonStyle.secondary, row=1
            )
            dungeons_btn.callback = self._atoraxxion
            self.add_item(dungeons_btn)

        if str(post_data.get("category", "")).lower() == "altar":
            altar_btn = discord.ui.Button(
                label="Altar-Stufe bearbeiten", style=discord.ButtonStyle.secondary, row=1
            )
            altar_btn.callback = self._altar
            self.add_item(altar_btn)

        self.add_item(ap_btn)

        back_btn = discord.ui.Button(
            label="Bearbeitung beenden", style=discord.ButtonStyle.secondary, row=2
        )
        back_btn.callback = self._back
        self.add_item(back_btn)

    async def edit_ap(self, interaction: discord.Interaction):
        await open_ap_form(self.cog, interaction, self.post_data, "adjust")

    async def _tag(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return
        self.cog.wizard.remember_wizard_interaction(self.session, interaction)
        await self.cog.wizard.send_day_selection(interaction, self.session)

    async def _size(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        self.cog.wizard.remember_wizard_interaction(self.session, interaction)

        current = int(self.post_data.get("max_players", 2))

        member = interaction.user if isinstance(interaction.user, discord.Member) else None
        allow_one = bool(member and _is_admin_only(member))

        view = PartySizeView(self.cog, self.session, current=current, allow_one=allow_one)
        await self.cog._edit_or_send_ephemeral(interaction, view.embed(), view)

    async def _details(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        self.cog.wizard.remember_wizard_interaction(self.session, interaction)

        defaults = dict(self.post_data)
        defaults["req_default"] = _default_req_for(self.post_data)

        await open_modal(interaction, DetailsModal(self.cog, self.session, defaults=defaults))

    async def _atoraxxion(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return
        self.cog.wizard.remember_wizard_interaction(self.session, interaction)
        await self.cog.wizard.send_atoraxxion_runs(
            interaction, self.session, back_target=Step.EDIT_MENU
        )

    async def _altar(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return
        self.cog.wizard.remember_wizard_interaction(self.session, interaction)
        await self.cog.wizard.send_altar_steps(interaction, self.session)

    async def _back(self, interaction: discord.Interaction):
        await interaction.response.edit_message(
            content="Bearbeitung beendet.", embed=None, view=None
        )

    def embed(self) -> discord.Embed:
        return discord.Embed(
            title="✏️ Suche bearbeiten",
            description=(
                "Du kannst nur bestehende Werte anpassen.\n"
                "Kategorie/Spot können nicht gewechselt werden.\n"
                "Wenn du etwas anderes suchst, starte bitte eine neue Gruppensuche."
            ),
        )
