from __future__ import annotations

from typing import TYPE_CHECKING

import discord

from .session import Step, WizardSession
from .settings import WIZARD_TIMEOUT_SECONDS

if TYPE_CHECKING:
    from .base import SearchCog


def build_back_button(
    label: str,
    target: str,
    view: WizardBaseView,
    *,
    row: int = 2,
) -> discord.ui.Button:
    button_label = "Zurück (Bearbeiten)" if view.session.mode == "edit" else f"Zurück ({label})"

    btn = discord.ui.Button(
        label=button_label,
        style=discord.ButtonStyle.secondary,
        row=row,
    )

    async def _cb(interaction: discord.Interaction):
        if interaction.user.id != view.session.user_id:
            await interaction.response.defer()
            return

        resolved_target = Step.EDIT_MENU if view.session.mode == "edit" else target
        try:
            await view.cog.wizard.send_step(interaction, view.session, resolved_target)
        except Exception as exc:
            view.cog._log(
                "error",
                "WIZARD_BACK",
                "back navigation failed",
                user_id=interaction.user.id,
                current_step=view.session.current_step or "",
                target=resolved_target,
                error=type(exc).__name__,
            )
            await view.cog._ephemeral_notice(
                interaction,
                "❌ Zurück-Navigation fehlgeschlagen. Bitte versuche es erneut.",
                ephemeral=True,
            )

    btn.callback = _cb
    return btn


class WizardBaseView(discord.ui.View):
    def __init__(
        self, cog: SearchCog, session: WizardSession, timeout_seconds: int = WIZARD_TIMEOUT_SECONDS
    ):
        super().__init__(timeout=timeout_seconds)
        self.cog = cog
        self.session = session
