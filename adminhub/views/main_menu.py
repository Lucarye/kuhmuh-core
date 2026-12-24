from __future__ import annotations

from typing import TYPE_CHECKING

import discord

from ..registry import AdminAction, AdminPanel

if TYPE_CHECKING:
    from ..admin_cog import AdminHubCog


async def _build_panel_embed(panel: AdminPanel, interaction: discord.Interaction) -> discord.Embed:
    embed = await discord.utils.maybe_coroutine(panel.build_embed, interaction)
    if panel.commands:
        lines = []
        for command in panel.commands:
            usage = f" — `{command.usage}`" if command.usage else ""
            lines.append(f"**{command.name}**{usage}\n{command.description}")
        embed.add_field(name="Funktionen", value="\n\n".join(lines)[:1024], inline=False)
    return embed


class AdminPanelView(discord.ui.View):
    """Private Modulseite. Jede Aktion prüft den aktuellen Stand erneut."""

    def __init__(self, cog: AdminHubCog, panel: AdminPanel) -> None:
        super().__init__(timeout=300)
        self.cog = cog
        self.panel = panel
        for action in panel.actions:
            button = discord.ui.Button(
                label=action.label[:80],
                style=discord.ButtonStyle.primary,
                custom_id=f"kuhmuh_adminhub_action:{panel.key}:{action.key}",
            )
            button.callback = self._make_action_callback(action)
            self.add_item(button)

        back_button = discord.ui.Button(
            label="Hauptmenü",
            style=discord.ButtonStyle.secondary,
            custom_id=f"kuhmuh_adminhub_back:{panel.key}",
            row=4,
        )
        back_button.callback = self._go_to_main_menu
        self.add_item(back_button)

    def _make_action_callback(self, action: AdminAction):
        async def callback(interaction: discord.Interaction) -> None:
            if await self.cog.check_access(interaction, self.panel, action):
                await action.callback(interaction)

        return callback

    async def _go_to_main_menu(self, interaction: discord.Interaction) -> None:
        if await self.cog.check_access(interaction):
            await interaction.response.edit_message(
                embed=self.cog.build_main_embed(),
                view=AdminHubView(self.cog, private=True),
            )


class AdminHubButton(discord.ui.Button):
    """Öffnet ein Modul, ohne das gemeinsame Menü zu ersetzen."""

    def __init__(self, cog: AdminHubCog, panel: AdminPanel, row: int, private: bool = False):
        super().__init__(
            label=panel.label[:80],
            style=discord.ButtonStyle.primary,
            custom_id=f"kuhmuh_adminhub_panel:{panel.key}",
            row=row,
        )
        self.cog = cog
        self.panel = panel
        self.private = private

    async def callback(self, interaction: discord.Interaction) -> None:
        if not await self.cog.check_access(interaction, self.panel):
            return
        embed = await _build_panel_embed(self.panel, interaction)
        view = AdminPanelView(self.cog, self.panel)
        if self.private:
            await interaction.response.edit_message(embed=embed, view=view)
        else:
            await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


class AdminHubView(discord.ui.View):
    """Persistentes Hauptmenü oder private Rücknavigation."""

    def __init__(self, cog: AdminHubCog, *, private: bool = False):
        super().__init__(timeout=300 if private else None)
        for index, panel in enumerate(cog.registry.all()):
            self.add_item(AdminHubButton(cog, panel, row=index // 5, private=private))
