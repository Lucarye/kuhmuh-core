from functools import partial

import discord

from adminhub.permissions import check_submission
from adminhub.registry import AdminAction, AdminCommandInfo, AdminPanel


class MessageModal(discord.ui.Modal, title="Nachricht untersuchen"):
    request = discord.ui.TextInput(
        label="Nachrichtenlink oder Kanal-ID Nachrichten-ID",
        placeholder="Optional --json anhängen",
        max_length=512,
    )

    def __init__(self, cog):
        super().__init__(timeout=300)
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        if not await check_submission(self.cog, "nachrichteninfo", interaction):
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        await self.cog.inspect_message(
            self.request.value, partial(interaction.followup.send, ephemeral=True)
        )


def build_panel(cog) -> AdminPanel:
    async def allowed(interaction):
        return cog.nachrichteninfo_prefix.is_enabled(interaction.guild) and await cog.bot.is_owner(
            interaction.user
        )

    async def open_form(interaction):
        await interaction.response.send_modal(MessageModal(cog))

    return AdminPanel(
        key="nachrichteninfo",
        label="Nachrichteninfo",
        description="Nachrichten analysieren (Bot-Owner).",
        build_embed=lambda _: discord.Embed(
            title="Nachrichteninfo",
            description="Gib einen Nachrichtenlink oder beide IDs ein. Mit `--json` erhältst du zusätzlich die Rohdaten als Datei.",
            color=discord.Color.blurple(),
        ),
        commands=(
            AdminCommandInfo(
                "[p]nachrichteninfo",
                "Analysiert Komponenten und Embeds.",
                "[p]nachrichteninfo <Link> [--json]",
            ),
        ),
        actions=(AdminAction("inspect", "Nachricht untersuchen", "Eingabe öffnen", open_form),),
        required_check=allowed,
    )
