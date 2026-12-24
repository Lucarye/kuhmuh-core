from datetime import UTC, datetime

import discord

PERMISSION_LABELS_DE = {
    "add_reactions": "Reaktionen hinzufügen",
    "administrator": "Administrator",
    "attach_files": "Dateien anhängen",
    "ban_members": "Mitglieder bannen",
    "change_nickname": "Eigenen Nickname ändern",
    "connect": "Mit Sprachkanal verbinden",
    "create_events": "Events erstellen",
    "create_expressions": "Ausdrücke erstellen",
    "create_instant_invite": "Einladungen erstellen",
    "create_private_threads": "Private Threads erstellen",
    "create_public_threads": "Öffentliche Threads erstellen",
    "deafen_members": "Mitglieder taubschalten",
    "embed_links": "Links einbetten",
    "external_emojis": "Externe Emojis verwenden",
    "external_stickers": "Externe Sticker verwenden",
    "kick_members": "Mitglieder kicken",
    "manage_channels": "Kanäle verwalten",
    "manage_emojis": "Emojis verwalten",
    "manage_emojis_and_stickers": "Emojis und Sticker verwalten",
    "manage_events": "Events verwalten",
    "manage_expressions": "Ausdrücke verwalten",
    "manage_guild": "Server verwalten",
    "manage_messages": "Nachrichten verwalten",
    "manage_nicknames": "Nicknames verwalten",
    "manage_permissions": "Berechtigungen verwalten",
    "manage_roles": "Rollen verwalten",
    "manage_threads": "Threads verwalten",
    "manage_webhooks": "Webhooks verwalten",
    "mention_everyone": "Everyone erwähnen",
    "moderate_members": "Mitglieder timeouten",
    "move_members": "Mitglieder verschieben",
    "mute_members": "Mitglieder stummschalten",
    "priority_speaker": "Prioritätssprecher",
    "read_message_history": "Nachrichtenverlauf lesen",
    "read_messages": "Nachrichten lesen",
    "request_to_speak": "Redeanfrage stellen",
    "send_messages": "Nachrichten senden",
    "send_messages_in_threads": "In Threads schreiben",
    "send_polls": "Umfragen senden",
    "send_tts_messages": "TTS-Nachrichten senden",
    "send_voice_messages": "Sprachnachrichten senden",
    "speak": "Sprechen",
    "stream": "Video/Stream",
    "use_application_commands": "App-Befehle verwenden",
    "use_embedded_activities": "Aktivitäten verwenden",
    "use_external_apps": "Externe Apps verwenden",
    "use_external_emojis": "Externe Emojis verwenden",
    "use_external_sounds": "Externe Sounds verwenden",
    "use_external_stickers": "Externe Sticker verwenden",
    "use_soundboard": "Soundboard verwenden",
    "use_voice_activation": "Sprachaktivierung verwenden",
    "view_audit_log": "Audit-Log ansehen",
    "view_channel": "Kanal ansehen",
    "view_creator_monetization_analytics": "Monetarisierungsanalyse ansehen",
    "view_guild_insights": "Server-Insights ansehen",
}

PERMISSION_ORDER = [
    "view_channel",
    "manage_channels",
    "manage_roles",
    "manage_permissions",
    "manage_webhooks",
    "create_instant_invite",
    "send_messages",
    "send_messages_in_threads",
    "create_public_threads",
    "create_private_threads",
    "embed_links",
    "attach_files",
    "add_reactions",
    "external_emojis",
    "use_external_emojis",
    "external_stickers",
    "use_external_stickers",
    "mention_everyone",
    "manage_messages",
    "manage_threads",
    "read_message_history",
    "send_tts_messages",
    "send_voice_messages",
    "send_polls",
    "use_application_commands",
    "use_embedded_activities",
    "use_external_apps",
    "connect",
    "speak",
    "stream",
    "use_soundboard",
    "use_external_sounds",
    "use_voice_activation",
    "priority_speaker",
    "mute_members",
    "deafen_members",
    "move_members",
    "request_to_speak",
    "manage_events",
    "create_events",
    "administrator",
    "view_audit_log",
    "view_guild_insights",
    "manage_guild",
    "manage_expressions",
    "create_expressions",
    "manage_emojis",
    "manage_emojis_and_stickers",
    "change_nickname",
    "manage_nicknames",
    "kick_members",
    "ban_members",
    "moderate_members",
    "view_creator_monetization_analytics",
]


def _build_member_rows(
    members: list[discord.Member],
    guild: discord.Guild,
) -> tuple[list[list[object]], set[int], set[int]]:
    roles = [role for role in guild.roles if not role.is_default()]
    roles.sort(reverse=True)

    rows: list[list[object]] = [
        [
            "Nickname",
            "Discord-Name",
            "Beitrittsdatum Server",
            "Beitrittsmethode",
            *[role.name for role in roles],
        ]
    ]

    for member in sorted(members, key=lambda m: m.joined_at or datetime.max.replace(tzinfo=UTC)):
        discord_name = (
            f"{member.name}#{member.discriminator}"
            if member.discriminator and member.discriminator != "0"
            else member.name
        )

        join_date = (
            member.joined_at.strftime("%d.%m.%Y %H:%M:%S") if member.joined_at else "Unbekannt"
        )
        member_role_ids = {role.id for role in member.roles}

        rows.append(
            [
                member.display_name,
                discord_name,
                join_date,
                "Unbekannt",
                *["X" if role.id in member_role_ids else "" for role in roles],
            ]
        )

    role_column_start = 5
    role_columns = set(range(role_column_start, role_column_start + len(roles)))
    return rows, role_columns, role_columns


def _build_role_rows(guild: discord.Guild) -> tuple[list[list[object]], set[int], set[int]]:
    # discord.Permissions iteriert nur kanonische Namen, keine Alias-Spalten.
    canonical = dict(discord.Permissions.none())
    permission_flags = [name for name in PERMISSION_ORDER if name in canonical]
    permission_flags.extend(sorted(canonical.keys() - set(permission_flags)))
    rows: list[list[object]] = [
        [
            "Rollenname",
            "Rollen-ID",
            "Farbe",
            "Position",
            "Erwähnbar",
            "Getrennt angezeigt",
            "Managed",
            "Mitglieder mit Rolle",
            *[PERMISSION_LABELS_DE.get(name, name) for name in permission_flags],
        ]
    ]

    roles = [role for role in guild.roles if not role.is_default()]
    roles.sort(reverse=True)

    for role in roles:
        permissions_map = dict(role.permissions)

        rows.append(
            [
                role.name,
                str(role.id),
                str(role.color),
                role.position,
                role.mentionable,
                role.hoist,
                role.managed,
                len(role.members),
                *["X" if permissions_map.get(name, False) else "" for name in permission_flags],
            ]
        )

    permission_column_start = 9
    permission_columns = set(
        range(permission_column_start, permission_column_start + len(permission_flags))
    )
    return rows, permission_columns, permission_columns


def export_sheets(guild: discord.Guild, members: list[discord.Member]):
    return [
        ("Mitglieder", *_build_member_rows(members, guild)),
        ("Rollenrechte", *_build_role_rows(guild)),
    ]
