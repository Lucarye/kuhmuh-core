import discord

from .settings import GUILD_ID, ROLE_NO_DM_ID_LIVE, ROLE_NO_DM_ID_TEST


class DMOptButton(discord.ui.Button):
    def __init__(self, which: str):
        super().__init__(
            label="DM Reminders: An/Aus",
            emoji="✉️",
            style=discord.ButtonStyle.secondary,
            custom_id=f"gsdash:dmopt:{which}",
        )
        self.which = which

    async def callback(self, interaction: discord.Interaction):
        if (
            not interaction.guild
            or interaction.guild.id != GUILD_ID
            or not isinstance(interaction.user, discord.Member)
        ):
            return

        member: discord.Member = interaction.user
        role_id = ROLE_NO_DM_ID_LIVE if self.which == "live" else ROLE_NO_DM_ID_TEST
        role = interaction.guild.get_role(int(role_id))
        if not role:
            await interaction.response.send_message("Rolle nicht gefunden.", ephemeral=True)
            return

        try:
            if role in member.roles:
                await member.remove_roles(role, reason="DM Opt-Out deaktiviert (wieder DMs)")
                await interaction.response.send_message(
                    "✅ Du bekommst wieder **DM-Reminders**.", ephemeral=True
                )
            else:
                await member.add_roles(role, reason="DM Opt-Out aktiviert (keine DMs)")
                await interaction.response.send_message(
                    "✅ Du bekommst **keine DM-Reminders** mehr.", ephemeral=True
                )
        except discord.HTTPException:
            await interaction.response.send_message(
                "❌ Konnte Rolle nicht ändern (Rechte?).", ephemeral=True
            )


class DashboardDMView(discord.ui.View):
    def __init__(self, which: str):
        super().__init__(timeout=None)
        self.add_item(DMOptButton(which))
