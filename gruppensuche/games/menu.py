from __future__ import annotations

from typing import TYPE_CHECKING, Generic, TypeVar

import discord

from ..settings import MUHKUH_EMOJI, WIZARD_TIMEOUT_SECONDS
from .generic import GroupForm
from .template import CreationSession, Game

if TYPE_CHECKING:
    from ..base import SearchCog


SessionT = TypeVar("SessionT", bound=CreationSession)


class SessionView(discord.ui.View, Generic[SessionT]):
    """Discord prüft vor jedem Button und Auswahlmenü, wem die Sitzung gehört."""

    def __init__(
        self, cog: SearchCog, session: SessionT, timeout_seconds: int = WIZARD_TIMEOUT_SECONDS
    ):
        super().__init__(timeout=timeout_seconds)
        self.cog = cog
        self.session = session

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if (
            interaction.user.id == self.session.user_id
            and interaction.guild_id == self.session.guild_id
        ):
            return True
        await self.cog._ephemeral_notice(
            interaction, "❌ Diese Auswahl gehört einer anderen Sitzung."
        )
        return False


class GameMenu(SessionView[CreationSession]):
    """Gemeinsamer Einstieg für Live- und Test-Suchen."""

    def __init__(self, cog: SearchCog, session: CreationSession, game: Game | None = None):
        super().__init__(cog, session)
        self.game = game
        if game is None:
            options = [
                discord.SelectOption(label=item.label, value=item.key, description=item.description)
                for item in self.cog.games.values()
            ]
        else:
            options = [discord.SelectOption(label=t.label, value=t.key) for t in game.templates]
        self.select = discord.ui.Select(
            placeholder="Vorlage wählen" if game else "Spiel oder generische Suche wählen",
            options=options,
        )
        self.select.callback = self.choose
        self.add_item(self.select)
        button = discord.ui.Button(
            label="Zurück (Spielauswahl)" if game else "Abbrechen",
            style=discord.ButtonStyle.secondary,
            row=1,
        )
        button.callback = self.back if game else self.cancel
        self.add_item(button)

    async def back(self, interaction: discord.Interaction):
        await return_to_games(self.cog, interaction, self.session)

    def embed(self) -> discord.Embed:
        title = self.game.label if self.game else "Gruppensuche erstellen"
        if self.game:
            description = "Wähle die passende Vorlage für deine Gruppe."
        else:
            description = "\n\n".join(
                f"**{game.label}**\n{game.description}" for game in self.cog.games.values()
            )
        return discord.Embed(title=f"{MUHKUH_EMOJI} {title}", description=description[:4096])

    async def choose(self, interaction: discord.Interaction):
        key = self.select.values[0]
        if self.game:
            game = self.game
            template = next(t for t in game.templates if t.key == key)
        else:
            game = self.cog.games[key]
            if game.open_wizard is not None:
                await game.open_wizard(self.cog, interaction, self.session)
                return
            if len(game.templates) > 1:
                view = GameMenu(self.cog, self.session, game)
                await interaction.response.edit_message(embed=view.embed(), view=view)
                return
            template = game.templates[0]
        await interaction.response.send_modal(GroupForm(self, game, template))

    async def cancel(self, interaction: discord.Interaction):
        self.stop()
        await interaction.response.edit_message(content="Suche abgebrochen.", embed=None, view=None)


async def return_to_games(
    cog: SearchCog, interaction: discord.Interaction, session: CreationSession
):
    fresh = CreationSession(session.user_id, session.guild_id, wizard_interaction=interaction)
    view = GameMenu(cog, fresh)
    await cog._edit_or_send_ephemeral(interaction, view.embed(), view)
