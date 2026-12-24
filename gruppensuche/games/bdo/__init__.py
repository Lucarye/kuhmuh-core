from __future__ import annotations

from typing import TYPE_CHECKING

import discord

from ..template import CreationSession, Game
from .rules import BdoRules
from .session import Step, WizardSession
from .settings import ENABLED_CATEGORIES, GAME_KEY
from .wizard import Wizard

if TYPE_CHECKING:
    from ...base import SearchCog


async def start(cog: SearchCog, interaction: discord.Interaction, session: CreationSession) -> None:
    if not any(ENABLED_CATEGORIES.values()):
        await cog._ephemeral_notice(interaction, "⚠️ Alle BDO-Vorlagen sind in Wartung.")
        return
    wizard = WizardSession(session.user_id, session.guild_id, wizard_interaction=interaction)
    await Wizard(cog).send_step(interaction, wizard, Step.START)


GAME = Game(
    GAME_KEY,
    "Black Desert Online (BDO)",
    "Muhhelfer, Gruppenspots, Pila Fe, Altar des Blutes und Atoraxxion.",
    open_wizard=start,
    rules=BdoRules(),
)
