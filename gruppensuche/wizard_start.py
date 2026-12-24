from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

import discord

from .core.timing import _format_day, _now_local
from .games.bdo.settings import CHEER_EMOJI, ENABLED_CATEGORIES, PILAFE_EMOJI
from .session import Step, WizardSession
from .settings import MUHKUH_EMOJI
from .wizard_base import WizardBaseView, build_back_button

if TYPE_CHECKING:
    from .base import SearchCog


CATEGORIES = {
    "muhhelfer": ("Muhhelfer (LoML Bosse)", MUHKUH_EMOJI),
    "spots": ("Gruppenspots (Mirumok / Gyfin / Olun / Edania)", CHEER_EMOJI),
    "pilafe": ("Pila Fe Schriftrollen", PILAFE_EMOJI),
    "altar": ("Altar des Blutes (Tower Defense)", "🩸"),
    "atoraxxion": ("Atoraxxion (Dungeon)", "🏛️"),
}


class StartSelect(discord.ui.Select):
    def __init__(self, host_view: StartView):
        options = [
            discord.SelectOption(
                label=label, value=key, emoji=emoji, default=key == host_view.session.category
            )
            for key, (label, emoji) in CATEGORIES.items()
            if ENABLED_CATEGORIES[key]
        ]
        super().__init__(
            placeholder="Wähle eine Kategorie...",
            min_values=1,
            max_values=1,
            options=options,
        )
        self.host_view = host_view

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.host_view.session.user_id:
            await self.host_view.cog._ephemeral_notice(interaction, "Das kannst nur du bedienen.")
            return

        picked = self.values[0]
        session = self.host_view.session
        if session.category != picked:
            self.host_view.session = WizardSession(
                session.user_id,
                session.guild_id,
                category=picked,
                wizard_interaction=session.wizard_interaction,
            )
        await self.host_view.cog.wizard.goto_next(interaction, self.host_view.session, Step.START)


class StartView(WizardBaseView):
    def __init__(self, cog: SearchCog, session: WizardSession):
        super().__init__(cog, session)
        self.add_item(StartSelect(self))

        if session.category:
            next_btn = discord.ui.Button(
                label="Weiter",
                style=discord.ButtonStyle.success,
                row=1,
            )
            next_btn.callback = self._next
            self.add_item(next_btn)

        cancel_btn = discord.ui.Button(
            label="Zurück",
            style=discord.ButtonStyle.secondary,
            row=1,
        )
        cancel_btn.callback = self._cancel
        self.add_item(cancel_btn)

    async def _next(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        if not self.session.category:
            await self.cog._ephemeral_notice(
                interaction,
                "Bitte wähle zuerst eine Kategorie.",
                ephemeral=True,
            )
            return

        await self.cog.wizard.goto_next(interaction, self.session, Step.START)

    async def _cancel(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        self.stop()
        await interaction.response.edit_message(
            content="Wizard beendet.",
            embed=None,
            view=None,
        )

    def embed(self) -> discord.Embed:
        lines = [
            f"• **{label}**" if ENABLED_CATEGORIES[key] else f"• ~~{label}~~ *(Wartung)*"
            for key, (label, _) in CATEGORIES.items()
        ]
        desc = (
            "Wähle, wofür du eine Gruppe suchst.\n\n"
            + "\n".join(lines)
            + "\n\nNach der Auswahl kannst du Details wie **Menge**, **Geplante Dauer** und **Startzeit** angeben."
        )

        return discord.Embed(
            title=f"{MUHKUH_EMOJI} Gruppensuche erstellen",
            description=desc,
        )


class DaySelectView(WizardBaseView):
    def __init__(self, cog: SearchCog, session: WizardSession):
        super().__init__(cog, session)

        self.back_target = cog.wizard.resolve_back_target_for_day(session)

        self._add_day_buttons()

        label_map = {
            Step.START: "Kategorie",
            Step.DIFFICULTY: "Schwierigkeit",
            Step.BOSSES: "Bosse",
            Step.SPOT: "Spot",
            Step.DOUBLE: "Doppelrun",
            Step.EDIT_MENU: "Bearbeiten",
        }
        back_label = label_map.get(self.back_target, "Zurück")
        self.add_item(build_back_button(back_label, self.back_target, self))

        if self.session.mode != "edit" and self.session.day_date_iso:
            next_btn = discord.ui.Button(
                label="Weiter",
                style=discord.ButtonStyle.success,
                row=2,
            )
            next_btn.callback = self._next
            self.add_item(next_btn)

    def embed(self) -> discord.Embed:
        return discord.Embed(
            title=f"{MUHKUH_EMOJI} Tag",
            description=(
                "Wähle den Tag, für den die Suche gedacht ist.\n"
                "Du kannst bis zu **7 Tage im Voraus** planen."
            ),
        )

    def _add_day_buttons(self):
        self._day_buttons: dict[str, discord.ui.Button] = {}

        today = _now_local().date()

        if not self.session.day_date_iso:
            self.session.day_date_iso = today.isoformat()

        days = [today + dt.timedelta(days=i) for i in range(7)]

        for idx, day in enumerate(days):
            iso = day.isoformat()

            label = f"Heute ({day.day:02d}.{day.month:02d}.)" if idx == 0 else _format_day(day)

            row = 0 if idx <= 2 else 1

            btn = discord.ui.Button(
                label=label,
                style=discord.ButtonStyle.primary,
                row=row,
            )

            async def _cb(interaction: discord.Interaction, iso_val=iso):
                if interaction.user.id != self.session.user_id:
                    await interaction.response.defer()
                    return

                self.session.day_date_iso = iso_val

                if self.session.mode == "edit":
                    self._refresh_day_styles()
                    await interaction.response.edit_message(view=self)
                    await self.cog.edits.apply(interaction, self.session, Step.DAY)
                    return

                self._refresh_day_styles()

                await self.cog.wizard.goto_next(interaction, self.session, Step.DAY)

            btn.callback = _cb
            self._day_buttons[iso] = btn
            self.add_item(btn)

        self._refresh_day_styles()

    def _refresh_day_styles(self):
        selected = self.session.day_date_iso or ""
        for iso, btn in self._day_buttons.items():
            btn.style = (
                discord.ButtonStyle.success if iso == selected else discord.ButtonStyle.primary
            )

    async def _next(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        if not self.session.day_date_iso:
            await self.cog._ephemeral_notice(
                interaction,
                "Bitte wähle zuerst einen Tag.",
                ephemeral=True,
            )
            return

        if self.session.mode == "edit":
            await self.cog.edits.apply(interaction, self.session, Step.DAY)
            return

        await self.cog.wizard.goto_next(interaction, self.session, Step.DAY)
