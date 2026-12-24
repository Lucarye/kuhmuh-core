from __future__ import annotations

from typing import TYPE_CHECKING

import discord

from .games.bdo.helpers import _boss_name, _sum_runs
from .games.bdo.settings import AKVK_NORMAL, AKVK_SCHWER, BOSSES
from .session import Step, WizardSession
from .settings import MUHKUH_EMOJI
from .wizard_base import WizardBaseView, build_back_button

if TYPE_CHECKING:
    from .base import SearchCog


class DifficultyView(WizardBaseView):
    def __init__(self, cog: SearchCog, session: WizardSession):
        super().__init__(cog, session)

        self.normal_btn = discord.ui.Button(
            label="Normal", style=discord.ButtonStyle.primary, row=0
        )
        self.schwer_btn = discord.ui.Button(label="Schwer", style=discord.ButtonStyle.danger, row=0)
        self.normal_btn.callback = self._pick_normal
        self.schwer_btn.callback = self._pick_schwer
        self.add_item(self.normal_btn)
        self.add_item(self.schwer_btn)

        self.add_item(build_back_button("Kategorie", Step.START, self, row=1))

        if session.difficulty:
            next_btn = discord.ui.Button(
                label="Weiter",
                style=discord.ButtonStyle.success,
                row=1,
            )
            next_btn.callback = self._next
            self.add_item(next_btn)

        self._refresh_styles()

    def _refresh_styles(self):
        picked = (self.session.difficulty or "").lower()
        self.normal_btn.style = (
            discord.ButtonStyle.success if picked == "normal" else discord.ButtonStyle.primary
        )
        self.schwer_btn.style = (
            discord.ButtonStyle.success if picked == "schwer" else discord.ButtonStyle.danger
        )

    async def _pick_normal(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return
        self.session.difficulty = "normal"
        await self.cog.wizard.goto_next(interaction, self.session, Step.DIFFICULTY)

    async def _pick_schwer(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return
        self.session.difficulty = "schwer"
        await self.cog.wizard.goto_next(interaction, self.session, Step.DIFFICULTY)

    async def _next(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        if not self.session.difficulty:
            await self.cog._ephemeral_notice(
                interaction,
                "Bitte wähle zuerst eine Schwierigkeit.",
                ephemeral=True,
            )
            return

        await self.cog.wizard.goto_next(interaction, self.session, Step.DIFFICULTY)

    def embed(self) -> discord.Embed:
        return discord.Embed(
            title=f"{MUHKUH_EMOJI} Muhhelfer – Schwierigkeit",
            description=(
                "Wähle die Schwierigkeit.\n\n"
                f"Normal → Empfohlen mind. AK/VK {AKVK_NORMAL}\n"
                f"Schwer → Empfohlen mind. AK/VK {AKVK_SCHWER}"
            ),
        )


class BossSelectView(WizardBaseView):
    def __init__(self, cog: SearchCog, session: WizardSession):
        super().__init__(cog, session)

        self._boss_buttons: dict[str, discord.ui.Button] = {}

        for idx, (key, name) in enumerate(BOSSES):
            row = 0 if idx < 5 else 1
            btn = discord.ui.Button(label=name, style=discord.ButtonStyle.secondary, row=row)
            btn.callback = self._make_toggle_boss(key)
            self._boss_buttons[key] = btn
            self.add_item(btn)

        self.add_item(build_back_button("Schwierigkeit", Step.DIFFICULTY, self, row=2))

        next_btn = discord.ui.Button(label="Weiter", style=discord.ButtonStyle.success, row=2)
        next_btn.callback = self._next
        self.add_item(next_btn)

        self._refresh_styles()

    def _refresh_styles(self):
        for key, btn in self._boss_buttons.items():
            if key in self.session.boss_runs:
                btn.style = discord.ButtonStyle.success
            else:
                btn.style = discord.ButtonStyle.secondary

    def _runs_info(self) -> str:
        total = _sum_runs(self.session.boss_runs)
        free = max(0, 5 - total)
        return f"Runs: {total}/5 (frei: {free})"

    def _make_toggle_boss(self, key: str):
        async def _cb(interaction: discord.Interaction):
            if interaction.user.id != self.session.user_id:
                await interaction.response.defer()
                return

            if key in self.session.boss_runs:
                del self.session.boss_runs[key]
            else:
                if _sum_runs(self.session.boss_runs) >= 5:
                    await self.cog._ephemeral_notice(
                        interaction, "Maximal 5 Runs insgesamt möglich.", ephemeral=True
                    )
                    return
                self.session.boss_runs[key] = 1

            self._refresh_styles()
            await interaction.response.edit_message(embed=self.embed(), view=self)

        return _cb

    async def _next(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        if not self.session.boss_runs:
            await self.cog._ephemeral_notice(
                interaction, "Bitte wähle mindestens 1 Boss.", ephemeral=True
            )
            return

        total = _sum_runs(self.session.boss_runs)
        has_double = any(v >= 2 for v in self.session.boss_runs.values())

        if self.session.mode == "edit":
            if has_double:
                await self.cog.wizard.send_double_run(interaction, self.session)
                return

            if total >= 5:
                await self.cog.edits.apply(interaction, self.session, Step.BOSSES)
                return

            await self.cog.wizard.send_double_run(interaction, self.session)
            return

        await self.cog.wizard.goto_next(interaction, self.session, Step.BOSSES)

    def embed(self) -> discord.Embed:
        diff = "Schwer" if self.session.difficulty == "schwer" else "Normal"
        req = AKVK_SCHWER if self.session.difficulty == "schwer" else AKVK_NORMAL
        return discord.Embed(
            title=f"{MUHKUH_EMOJI} Muhhelfer – Bossauswahl",
            description=(
                f"**Schwierigkeit:** {diff}\n"
                f"**Empfohlen mind. AK/VK:** {req}\n\n"
                "Wähle bis zu **5 Runs**.\n"
                "Optional: **Doppel-Runs** können im nächsten Schritt markiert werden.\n"
                "Beispiel: **3 Runs** auswählen, davon **2** im nächsten Schritt als Doppelrun markieren.\n"
                "Doppelrun = Boss wird **2×** gelaufen (⚠️ **2. Charakter erforderlich**).\n\n"
                f"{self._runs_info()}"
            ),
        )


class DoubleRunView(WizardBaseView):
    def __init__(self, cog: SearchCog, session: WizardSession):
        super().__init__(cog, session)

        self._dr_buttons: dict[str, discord.ui.Button] = {}

        selected = list(session.boss_runs.keys())
        order = [k for k, _ in BOSSES]
        selected.sort(key=lambda k: order.index(k) if k in order else 999)

        for idx, key in enumerate(selected):
            name = _boss_name(key)
            btn = discord.ui.Button(
                label=f"Doppel Run: {name}",
                style=discord.ButtonStyle.secondary,
                row=0 if idx < 5 else 1,
            )
            btn.callback = self._make_toggle_double(key)
            self._dr_buttons[key] = btn
            self.add_item(btn)

        self.add_item(build_back_button("Bosse", Step.BOSSES, self, row=2))

        next_label = "Speichern" if session.mode == "edit" else "Weiter"
        next_btn = discord.ui.Button(label=next_label, style=discord.ButtonStyle.success, row=2)
        next_btn.callback = self._next
        self.add_item(next_btn)

        self._refresh_styles()

    def _free_runs(self) -> int:
        return max(0, 5 - _sum_runs(self.session.boss_runs))

    def _refresh_styles(self):
        for key, btn in self._dr_buttons.items():
            if self.session.boss_runs.get(key, 1) >= 2:
                btn.style = discord.ButtonStyle.success
            else:
                btn.style = discord.ButtonStyle.secondary

    def _make_toggle_double(self, key: str):
        async def _cb(interaction: discord.Interaction):
            if interaction.user.id != self.session.user_id:
                await interaction.response.defer()
                return

            current = self.session.boss_runs.get(key, 1)
            if current >= 2:
                self.session.boss_runs[key] = 1
            else:
                if self._free_runs() <= 0:
                    await self.cog._ephemeral_notice(
                        interaction,
                        "Keine freien Runs mehr. Maximal 5 Runs insgesamt.",
                        ephemeral=True,
                    )
                    return
                self.session.boss_runs[key] = 2

            self._refresh_styles()
            await interaction.response.edit_message(embed=self.embed(), view=self)

        return _cb

    async def _next(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            await interaction.response.defer()
            return

        if self.session.mode == "edit":
            await self.cog.edits.apply(interaction, self.session, Step.BOSSES)
            return

        await self.cog.wizard.goto_next(interaction, self.session, Step.DOUBLE)

    def embed(self) -> discord.Embed:
        diff = "Schwer" if self.session.difficulty == "schwer" else "Normal"
        req = AKVK_SCHWER if self.session.difficulty == "schwer" else AKVK_NORMAL

        lines = []
        has_double = False
        for key, runs in self.session.boss_runs.items():
            name = _boss_name(key)
            if runs >= 2:
                has_double = True
                lines.append(f"• {name} (Doppel Run)")
            else:
                lines.append(f"• {name}")

        chosen_text = "\n".join(lines) if lines else "—"
        extra = "\n\n⚠️ 2. Charakter erforderlich." if has_double else ""

        return discord.Embed(
            title=f"{MUHKUH_EMOJI} Muhhelfer – Doppel Run",
            description=(
                f"Schwierigkeit: {diff}\n"
                f"Empfohlen mind. AK/VK: {req}\n\n"
                "Ausgewählte Bosse:\n"
                f"{chosen_text}\n\n"
                "Markiere Boss(e) als Doppel Run (Toggle)."
                f"{extra}\n\n"
                f"Runs: {_sum_runs(self.session.boss_runs)}/5 (frei: {self._free_runs()})"
            ),
        )
