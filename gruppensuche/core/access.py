from __future__ import annotations

import discord

from ..settings import ADMIN_ROLE_ID, OFFIZIER_ROLE_ID


def _member_from_interaction(interaction: discord.Interaction) -> discord.Member | None:
    if isinstance(interaction.user, discord.Member):
        return interaction.user
    if interaction.guild:
        return interaction.guild.get_member(interaction.user.id)
    return None


def _has_mod_rights(member: discord.Member) -> bool:
    role_ids = {r.id for r in member.roles}
    if ADMIN_ROLE_ID and ADMIN_ROLE_ID in role_ids:
        return True
    return bool(OFFIZIER_ROLE_ID and OFFIZIER_ROLE_ID in role_ids)


def _is_admin_only(member: discord.Member) -> bool:
    if not ADMIN_ROLE_ID:
        return False
    return ADMIN_ROLE_ID in {r.id for r in member.roles}
