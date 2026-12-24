from copy import copy

import discord
from redbot.core import commands


async def can_run_prefix(bot, command, interaction: discord.Interaction) -> bool:
    """Prüft Reds Befehlsregeln für die klickende Person, ohne den Befehl auszuführen."""
    if interaction.message is None or not command.is_enabled(interaction.guild):
        return False
    # Bei einer Button-Interaktion wäre der Autor der Originalnachricht der Bot.
    message = copy(interaction.message)
    message.author = interaction.user
    message.content = ""
    ctx = await bot.get_context(message)
    ctx.command = command
    ctx.invoked_with = command.name
    try:
        return await command.can_run(ctx)
    except commands.CommandError:
        return False


async def check_submission(cog, key: str, interaction: discord.Interaction) -> bool:
    """Formulare können auch nach einem Reload oder Rollenwechsel abgeschickt werden."""
    hub = cog.bot.get_cog("AdminHubCog")
    panel = hub.registry.get(key) if hub else None
    if panel is None or cog.bot.get_cog(cog.qualified_name) is not cog:
        await interaction.response.send_message(
            "⚠️ Das Modul ist nicht mehr verfügbar. Bitte öffne den Admin-Hub erneut.",
            ephemeral=True,
        )
        return False
    return await hub.check_access(interaction, panel)
