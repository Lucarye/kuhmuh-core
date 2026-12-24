from __future__ import annotations

from typing import TYPE_CHECKING

import discord

from .games.bdo.helpers import _olun_tier_label
from .games.bdo.settings import (
    ACTIVE_SPOTS,
    CHEER_EMOJI,
    OLUN_EMOJI,
    OLUN_REQ,
    OLUN_TOTAL_AP,
    SPOT_REQ,
    SPOT_TOTAL_AP,
    SPOTS,
)
from .session import Step, WizardSession
from .wizard_base import WizardBaseView, build_back_button

if TYPE_CHECKING:
    from .base import SearchCog


class SpotSelectView(WizardBaseView):
    def __init__(self, cog: SearchCog, session: WizardSession):
        super().__init__(cog, session)
        self._spot_buttons: dict[str, discord.ui.Button] = {}

        for key, label in SPOTS:
            if key not in ACTIVE_SPOTS:
                continue
            button = discord.ui.Button(label=label, style=discord.ButtonStyle.primary, row=0)
            button.callback = self._pick_spot(key)
            self._spot_buttons[key] = button
            self.add_item(button)

        self.add_item(build_back_button("Kategorie", Step.START, self, row=1))

        if session.spot_key:
            next_btn = discord.ui.Button(
                label="Weiter",
                style=discord.ButtonStyle.success,
                row=1,
            )
            next_btn.callback = self._next
            self.add_item(next_btn)

        self._refresh_styles()

    def _refresh_styles(self):
        picked = (self.session.spot_key or "").lower()
        for key, btn in self._spot_buttons.items():
            btn.style = (
                discord.ButtonStyle.success if key == picked else discord.ButtonStyle.primary
            )

    def _pick_spot(self, key: str):
        async def select(interaction: discord.Interaction):
            if interaction.user.id != self.session.user_id:
                await interaction.response.defer()
                return
            if key != self.session.spot_key:
                self.session.spot_key = key
                self.session.olun_tier = None
                self.session.day_date_iso = None
                self.session.max_players = None
                self.session.duration_text = None
                self.session.start_text = None
                self.session.req_text = None
                self.session.notes = None
            await self.cog.wizard.goto_next(interaction, self.session, Step.SPOT)

        return select

    def embed(self) -> discord.Embed:
        lines = ["Wähle den Spot, für den du eine Gruppe suchst."]
        for key, label in SPOTS:
            if key not in ACTIVE_SPOTS:
                continue
            lines.append(f"\n**{label}**")
            if key == "olun":
                lines.extend(
                    f"• {_olun_tier_label(tier)} → Empfohlen mind. {req} | {OLUN_TOTAL_AP[tier]}"
                    for tier, req in OLUN_REQ.items()
                )
            else:
                lines.extend([f"• Empfohlen mind. {SPOT_REQ[key]}", f"• {SPOT_TOTAL_AP[key]}"])
        return discord.Embed(
            title=f"{CHEER_EMOJI} Gruppensuche – Spots", description="\n".join(lines)
        )

    async def _next(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        if not self.session.spot_key:
            await self.cog._ephemeral_notice(
                interaction,
                "Bitte wähle zuerst einen Spot.",
                ephemeral=True,
            )
            return

        await self.cog.wizard.goto_next(interaction, self.session, Step.SPOT)


class OlunTierView(WizardBaseView):
    def __init__(self, cog: SearchCog, session: WizardSession):
        super().__init__(cog, session)

        self.btn_normal = discord.ui.Button(
            label="Normal", style=discord.ButtonStyle.primary, row=0
        )
        self.btn_d1 = discord.ui.Button(label="Dehkia 1", style=discord.ButtonStyle.primary, row=0)
        self.btn_d2 = discord.ui.Button(label="Dehkia 2", style=discord.ButtonStyle.primary, row=0)

        self.btn_normal.callback = self._pick("normal")
        self.btn_d1.callback = self._pick("dehkia1")
        self.btn_d2.callback = self._pick("dehkia2")

        self.add_item(self.btn_normal)
        self.add_item(self.btn_d1)
        self.add_item(self.btn_d2)

        self.add_item(build_back_button("Spot", Step.SPOT, self, row=1))

        if session.olun_tier:
            next_btn = discord.ui.Button(
                label="Weiter",
                style=discord.ButtonStyle.success,
                row=1,
            )
            next_btn.callback = self._next
            self.add_item(next_btn)

        self._refresh_styles()

    def _refresh_styles(self):
        chosen = (self.session.olun_tier or "").lower()

        self.btn_normal.style = discord.ButtonStyle.primary
        self.btn_d1.style = discord.ButtonStyle.primary
        self.btn_d2.style = discord.ButtonStyle.primary

        if chosen == "normal":
            self.btn_normal.style = discord.ButtonStyle.success
        elif chosen == "dehkia1":
            self.btn_d1.style = discord.ButtonStyle.success
        elif chosen == "dehkia2":
            self.btn_d2.style = discord.ButtonStyle.success

    def _pick(self, tier: str):
        async def _cb(interaction: discord.Interaction):
            if interaction.user.id != self.session.user_id:
                await interaction.response.defer()
                return

            self.session.olun_tier = tier
            await self.cog.wizard.goto_next(interaction, self.session, Step.OLUN_TIER)

        return _cb

    async def _next(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        if not self.session.olun_tier:
            await self.cog._ephemeral_notice(
                interaction,
                "Bitte wähle zuerst eine Olun-Stufe.",
                ephemeral=True,
            )
            return

        await self.cog.wizard.goto_next(interaction, self.session, Step.OLUN_TIER)

    def embed(self) -> discord.Embed:
        tier = (self.session.olun_tier or "").lower()

        def _line(key: str, label: str) -> str:
            req = OLUN_REQ.get(key, "—")
            total = OLUN_TOTAL_AP.get(key, "—")
            picked = tier == key
            mark = "✅ " if picked else "• "
            return f"{mark}**{label}:** {req} | {total}"

        chosen_label = _olun_tier_label(tier) if tier else "—"

        info_block = "\n".join(
            [
                _line("normal", "Normal"),
                _line("dehkia1", "Dehkia 1"),
                _line("dehkia2", "Dehkia 2"),
            ]
        )

        return discord.Embed(
            title=f"{OLUN_EMOJI} Olun – Stufe",
            description=(
                f"Wähle die Stufe für **Olun**.\n\n**Auswahl:** {chosen_label}\n\n{info_block}\n"
            ),
        )
