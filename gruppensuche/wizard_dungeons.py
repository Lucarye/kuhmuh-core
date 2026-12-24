from __future__ import annotations

from typing import TYPE_CHECKING

import discord

from .games.bdo.altar import (
    ALTAR_BOSS_BY_STEP,
    ALTAR_REQUIRED_STATS_BY_STEP,
    _build_altar_values_embed,
    _fmt_altar_stage,
)
from .games.bdo.settings import ATORAXXION_DUNGEONS
from .session import Step, WizardSession
from .settings import WIZARD_TIMEOUT_SECONDS
from .wizard_base import WizardBaseView, build_back_button

if TYPE_CHECKING:
    from .base import SearchCog


class AtoraxxionRunView(WizardBaseView):
    """
    Atoraxxion: Mehrfachauswahl (4 Dungeons) + Schnellwahl "Kompletter Run".
    - Kein extra Ephemeral
    - Weiter nur wenn mind. 1 Dungeon gewählt
    - Wenn alle 4 gewählt -> wie "Kompletter Run" behandeln
    """

    def __init__(self, cog: SearchCog, session: WizardSession, back_target: str):
        super().__init__(cog, session, timeout_seconds=WIZARD_TIMEOUT_SECONDS)

        self._dungeon_runs = ATORAXXION_DUNGEONS
        self._all_keys = {k for k, _ in self._dungeon_runs}

        if not isinstance(getattr(self.session, "atoraxxion_runs", None), list):
            self.session.atoraxxion_runs = []

        self._run_buttons: dict[str, discord.ui.Button] = {}
        for key, label in self._dungeon_runs:
            btn = discord.ui.Button(
                label=label,
                style=discord.ButtonStyle.secondary,
                row=0,
            )
            btn.callback = self._make_toggle_cb(key)
            self._run_buttons[key] = btn
            self.add_item(btn)

        full_btn = discord.ui.Button(
            label="Kompletter Run",
            style=discord.ButtonStyle.primary,
            row=1,
        )
        full_btn.callback = self._pick_full
        self.add_item(full_btn)

        next_label = "Speichern" if self.session.mode == "edit" else "Weiter"

        next_btn = discord.ui.Button(
            label=next_label,
            style=discord.ButtonStyle.success,
            row=1,
        )
        next_btn.callback = self._next
        self.add_item(next_btn)

        self.add_item(build_back_button("Kategorie", back_target, self, row=2))

        self._refresh_styles()

    def embed(self) -> discord.Embed:
        chosen = set(self.session.atoraxxion_runs or [])
        chosen = chosen & self._all_keys

        if chosen == self._all_keys and len(self._all_keys) == 4:
            selection_line = "**Auswahl:** Kompletter Run"
        elif chosen:
            names = [label for (k, label) in self._dungeon_runs if k in chosen]
            selection_line = "**Auswahl:** " + " • ".join(names)
        else:
            selection_line = "**Auswahl:** —"

        return discord.Embed(
            title="🏛️ Gruppensuche – Atoraxxion",
            description=(
                "Wähle einen oder mehrere Dungeons.\n"
                "• **Kompletter Run** = alle 4\n"
                "• **Weiter** erst, wenn mindestens 1 Dungeon gewählt ist\n\n"
                f"{selection_line}"
            ),
        )

    def _refresh_styles(self):
        chosen = set(self.session.atoraxxion_runs or [])
        chosen = chosen & self._all_keys

        for k, btn in self._run_buttons.items():
            btn.style = (
                discord.ButtonStyle.success if (k in chosen) else discord.ButtonStyle.secondary
            )

    def _make_toggle_cb(self, key: str):
        async def _cb(interaction: discord.Interaction):
            if interaction.user.id != self.session.user_id:
                await interaction.response.defer()
                return

            chosen = set(self.session.atoraxxion_runs or [])
            chosen = chosen & self._all_keys

            if key in chosen:
                chosen.remove(key)
            else:
                chosen.add(key)

            if chosen == self._all_keys:
                self.session.atoraxxion_runs = list(self._all_keys)
            else:
                self.session.atoraxxion_runs = list(chosen)

            self._refresh_styles()
            await interaction.response.edit_message(embed=self.embed(), view=self)

        return _cb

    async def _pick_full(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        self.session.atoraxxion_runs = list(self._all_keys)
        self._refresh_styles()

        if self.session.mode == "edit":
            await self.cog.edits.apply(interaction, self.session, Step.ATORAXXION_RUNS)
            return

        await self.cog.wizard.goto_next(interaction, self.session, Step.ATORAXXION_RUNS)

    async def _next(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        chosen = set(self.session.atoraxxion_runs or [])
        chosen = chosen & self._all_keys
        if not chosen:
            await self.cog._ephemeral_notice(
                interaction, "Bitte wähle mindestens einen Dungeon aus.", ephemeral=True
            )
            return

        if chosen == self._all_keys:
            self.session.atoraxxion_runs = list(self._all_keys)
        else:
            self.session.atoraxxion_runs = list(chosen)

        if self.session.mode == "edit":
            await self.cog.edits.apply(interaction, self.session, Step.ATORAXXION_RUNS)
            return

        await self.cog.wizard.goto_next(interaction, self.session, Step.ATORAXXION_RUNS)


class AltarStepSelect(discord.ui.Select):
    def __init__(self, host_view: AltarStepView, which: str, current: int | None = None):
        self.host_view = host_view
        self.which = which

        options = []
        for n in range(1, 25):
            label = f"Stufe {n}"
            boss = ALTAR_BOSS_BY_STEP.get(n)
            if boss:
                label += f" – {boss}"
            stats = ALTAR_REQUIRED_STATS_BY_STEP[n]
            desc = f"{stats['ap']} AP / {stats['dp']} VK"
            options.append(
                discord.SelectOption(
                    label=label,
                    value=str(n),
                    description=desc,
                    default=(current == n),
                )
            )

        placeholder = (
            "Deine höchste Altar-Stufe (1-24)..."
            if which == "cleared"
            else "Geplante Ziel-Stufe (1-24)..."
        )
        super().__init__(
            placeholder=placeholder,
            min_values=1,
            max_values=1,
            options=options,
            row=0 if which == "cleared" else 1,
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.host_view.session.user_id:
            await self.host_view.cog._ephemeral_notice(interaction, "Das kannst nur du bedienen.")
            return

        picked = int(self.values[0])

        if self.which == "cleared":
            self.host_view.session.altar_cleared_step = picked
        else:
            self.host_view.session.altar_target_step = picked

        new_view = AltarStepView(self.host_view.cog, self.host_view.session)
        if self.which == "cleared" and self.host_view.session.altar_target_step is None:
            await interaction.response.edit_message(view=new_view)
            return
        await interaction.response.edit_message(embed=new_view.embed(), view=new_view)


class AltarStepView(WizardBaseView):
    def __init__(self, cog: SearchCog, session: WizardSession):
        super().__init__(cog, session)

        self.add_item(AltarStepSelect(self, "cleared", session.altar_cleared_step))
        self.add_item(AltarStepSelect(self, "target", session.altar_target_step))

        self.add_item(
            build_back_button(
                "Bearbeiten" if session.mode == "edit" else "Größe",
                Step.EDIT_MENU if session.mode == "edit" else Step.PARTY,
                self,
                row=2,
            )
        )

        next_label = "Speichern" if session.mode == "edit" else "Weiter"
        next_btn = discord.ui.Button(
            label=next_label,
            style=discord.ButtonStyle.success,
            row=2,
        )
        next_btn.callback = self._next
        self.add_item(next_btn)

    async def _next(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        if self.session.altar_cleared_step is None:
            await self.cog._ephemeral_notice(interaction, "Bitte wähle deine höchste Altar-Stufe.")
            return

        if self.session.altar_target_step is None:
            await self.cog._ephemeral_notice(interaction, "Bitte wähle die geplante Ziel-Stufe.")
            return

        if self.session.mode == "edit":
            await self.cog.edits.apply(interaction, self.session, Step.ALTAR_STEP)
            return

        await self.cog.wizard.goto_next(interaction, self.session, Step.ALTAR_STEP)

    def embed(self) -> discord.Embed:
        cleared = self.session.altar_cleared_step
        target = self.session.altar_target_step

        cleared_txt = _fmt_altar_stage(cleared)
        target_txt = _fmt_altar_stage(target)
        return _build_altar_values_embed(
            start_step=cleared,
            target_step=target,
            title="🩸 Gruppensuche – Altar des Blutes",
            description=(
                "Wähle die Altar-Stufen für deine Suche.\n\n"
                f"**Deine höchste Altar-Stufe:** {cleared_txt}\n"
                f"**Geplante Ziel-Stufe:** {target_txt}"
            ),
        )
