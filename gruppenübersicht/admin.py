import discord

from adminhub.permissions import check_submission
from adminhub.registry import AdminAction, AdminCommandInfo, AdminPanel

from .cog import SOURCES, _can_post_dashboard, _can_refresh_dashboard


def can_post(interaction: discord.Interaction) -> bool:
    return isinstance(interaction.user, discord.Member) and _can_post_dashboard(interaction.user)


class DashboardChannel(discord.ui.ChannelSelect):
    def __init__(self, cog, which: str):
        super().__init__(
            placeholder=f"Zielkanal für {which.upper()} auswählen",
            channel_types=[discord.ChannelType.text],
        )
        self.cog = cog
        self.which = which

    async def callback(self, interaction: discord.Interaction):
        if not await check_submission(self.cog, "gruppenübersicht", interaction):
            return
        if (
            not isinstance(interaction.user, discord.Member)
            or not _can_post_dashboard(interaction.user)
            or not interaction.guild
        ):
            await interaction.response.send_message(
                "❌ Nur Admins dürfen das Dashboard verschieben.", ephemeral=True
            )
            return
        channel = interaction.guild.get_channel(self.values[0].id)
        if (
            not isinstance(channel, discord.TextChannel)
            or not channel.permissions_for(interaction.user).view_channel
        ):
            await interaction.response.send_message(
                "❌ Der Zielkanal ist nicht verfügbar.", ephemeral=True
            )
            return
        await self.cog.run_dashboard(interaction, self.which, "post", channel)


def actions_for(cog, which: str) -> tuple[AdminAction, AdminAction]:
    async def refresh(interaction):
        await cog.run_dashboard(interaction, which, "refresh")

    async def select_channel(interaction):
        view = discord.ui.View(timeout=120)
        view.add_item(DashboardChannel(cog, which))
        await interaction.response.send_message(
            f"Das {which.upper()}-Dashboard wird im gewählten Kanal gepostet. Ein bisheriges Dashboard wird dabei verschoben.",
            view=view,
            ephemeral=True,
        )

    return (
        AdminAction(
            f"{which}_refresh",
            f"{which.upper()} aktualisieren",
            "Im bisherigen Kanal aktualisieren",
            refresh,
        ),
        AdminAction(
            f"{which}_post",
            f"{which.upper()} platzieren",
            "Zielkanal wählen",
            select_channel,
            required_check=can_post,
        ),
    )


def build_panel(cog) -> AdminPanel:
    async def overview(interaction):
        settings = await cog.config.guild(interaction.guild).all()
        embed = discord.Embed(
            title="Gruppenübersicht",
            description="Admins und Offiziere können aktualisieren. Nur Admins können den Zielkanal ändern.",
            color=discord.Color.blurple(),
        )
        for key, source in SOURCES.items():
            channel = settings[f"dashboard_{key}_channel_id"]
            target = f"<#{channel}>" if channel else "Kein Zielkanal"
            status = "geladen" if cog.bot.get_cog(source) else "nicht geladen"
            embed.add_field(name=key.upper(), value=f"{target}\n{source} {status}", inline=True)
        return embed

    return AdminPanel(
        key="gruppenübersicht",
        label="Gruppenübersicht",
        description="Live- und Test-Dashboard verwalten.",
        build_embed=overview,
        commands=(
            AdminCommandInfo(
                "/dashboard",
                "Aktualisiert oder verschiebt das ausgewählte Dashboard.",
                "/dashboard bereich aktion",
            ),
        ),
        actions=(*actions_for(cog, "live"), *actions_for(cog, "test")),
        required_check=lambda interaction: (
            isinstance(interaction.user, discord.Member)
            and _can_refresh_dashboard(interaction.user)
        ),
    )
