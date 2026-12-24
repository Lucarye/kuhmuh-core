from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

import discord

from .categories import _allowed_party_range
from .games.bdo.helpers import _olun_tier_label, _party_size_help_text, _spot_name
from .games.bdo.settings import (
    AKVK_NORMAL,
    AKVK_SCHWER,
    CHEER_EMOJI,
    GYFIN_EMOJI,
    MIRUMOK_EMOJI,
    OLUN_EMOJI,
    OLUN_REQ,
    OLUN_TOTAL_AP,
    PILAFE_EMOJI,
    SPOT_REQ,
    SPOT_TOTAL_AP,
)
from .session import Step, WizardSession
from .settings import MUHKUH_EMOJI
from .wizard_base import WizardBaseView

if TYPE_CHECKING:
    from .base import SearchCog


class PartySizeSelect(discord.ui.Select):
    def __init__(
        self, host_view: PartySizeView, min_n: int, max_n: int, current: int | None = None
    ):
        options = []
        for n in range(min_n, max_n + 1):
            opt = discord.SelectOption(label=str(n), value=str(n), default=(current == n))
            options.append(opt)

        super().__init__(
            placeholder="Wähle die maximale Teilnehmerzahl (inkl. dir)...",
            min_values=1,
            max_values=1,
            options=options,
        )
        self.host_view = host_view

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.host_view.session.user_id:
            await self.host_view.cog._ephemeral_notice(interaction, "Das kannst nur du bedienen.")
            return

        self.host_view.session.max_players = int(self.values[0])

        if self.host_view.session.mode == "create":
            await self.host_view.cog.wizard.goto_next(
                interaction, self.host_view.session, Step.PARTY
            )
            return

        with contextlib.suppress(discord.InteractionResponded):
            await interaction.response.defer(ephemeral=True)

        await self.host_view.cog.edits.apply(interaction, self.host_view.session, Step.PARTY)


class PartySizeView(WizardBaseView):
    def __init__(
        self,
        cog: SearchCog,
        session: WizardSession,
        current: int | None = None,
        *,
        allow_one: bool = False,
    ):
        super().__init__(cog, session)
        self.allow_one = allow_one

        mn, mx = _allowed_party_range(session.category or "")

        if self.allow_one:
            mn = 1

        self.add_item(PartySizeSelect(self, mn, mx, current=current))
        back_btn = discord.ui.Button(
            label="Zurück (Bearbeiten)" if session.mode == "edit" else "Zurück (Tag)",
            style=discord.ButtonStyle.secondary,
            row=1,
        )
        back_btn.callback = self._back
        self.add_item(back_btn)

        if session.mode == "create" and session.max_players is not None:
            next_btn = discord.ui.Button(
                label="Weiter",
                style=discord.ButtonStyle.success,
                row=1,
            )
            next_btn.callback = self._next
            self.add_item(next_btn)

    async def _next(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        if self.session.max_players is None:
            await self.cog._ephemeral_notice(
                interaction,
                "Bitte wähle zuerst die maximale Teilnehmerzahl.",
                ephemeral=True,
            )
            return

        await self.cog.wizard.goto_next(interaction, self.session, Step.PARTY)

    async def _back(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        target = Step.EDIT_MENU if self.session.mode == "edit" else Step.DAY
        await self.cog.wizard.send_step(interaction, self.session, target)

    def embed(self) -> discord.Embed:
        mn, mx = _allowed_party_range(self.session.category or "")

        if self.allow_one:
            mn = 1

        if self.session.category == "muhhelfer":
            diff = "Schwer" if self.session.difficulty == "schwer" else "Normal"
            req = AKVK_SCHWER if self.session.difficulty == "schwer" else AKVK_NORMAL
            return discord.Embed(
                title=f"{MUHKUH_EMOJI} Muhhelfer – Gruppengröße",
                description=(
                    f"Schwierigkeit: {diff}\n"
                    f"Empfohlen mind. AK/VK: {req}\n\n"
                    f"{_party_size_help_text(mn, mx)}"
                ),
            )

        if self.session.category == "spots" and self.session.spot_key:
            spot = self.session.spot_key
            if spot == "mirumok":
                emoji = MIRUMOK_EMOJI
            elif spot == "gyfin":
                emoji = GYFIN_EMOJI
            elif spot == "olun":
                emoji = OLUN_EMOJI
            else:
                emoji = CHEER_EMOJI

            if spot == "olun":
                tier = (self.session.olun_tier or "normal").lower()
                req = OLUN_REQ.get(tier, "")
                total = OLUN_TOTAL_AP.get(tier, "")
                tier_label = _olun_tier_label(tier)

                return discord.Embed(
                    title=f"{emoji} Olun ({tier_label}) – Gruppengröße",
                    description=(
                        f"• Empfohlen mind. {req}\n• {total}\n\n{_party_size_help_text(mn, mx)}"
                    ),
                )

            return discord.Embed(
                title=f"{emoji} {_spot_name(spot)} – Gruppengröße",
                description=(
                    f"• Empfohlen mind. {SPOT_REQ.get(spot, '')}\n"
                    f"• {SPOT_TOTAL_AP.get(spot, '')}\n\n"
                    f"{_party_size_help_text(mn, mx)}"
                ),
            )

        if self.session.category == "pilafe":
            return discord.Embed(
                title=f"{PILAFE_EMOJI} Gruppensuche – Pila Fe",
                description=_party_size_help_text(mn, mx),
            )

        if (self.session.category or "").lower() == "altar":
            return discord.Embed(
                title="🩸 Gruppensuche – Altar des Blutes",
                description=_party_size_help_text(mn, mx),
            )

        if (self.session.category or "").lower() == "atoraxxion":
            return discord.Embed(
                title="🏛️ Gruppensuche – Atoraxxion",
                description=_party_size_help_text(mn, mx),
            )

        return discord.Embed(title="Gruppengröße", description=_party_size_help_text(mn, mx))
