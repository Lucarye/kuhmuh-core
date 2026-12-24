from __future__ import annotations

from typing import ClassVar

import discord

from ..posts.views import PublicPostView
from ..settings import MUHKUH_EMOJI


class RegistrationError(ValueError):
    """Erwartete Ablehnung einer Anmeldung."""


class GameRules:
    """Vorgaben für ein einfaches Spiel. Sonderregeln ergänzt das jeweilige Spiel."""

    view: type[PublicPostView] = PublicPostView
    legacy_categories: tuple[str, ...] = ()
    member_fields: tuple[str, ...] = ()
    manual_reserve = False
    allow_ping = False
    delete_when_closed = True
    hint = "Bei voller Gruppe kommst du auf die Warteliste und rückst automatisch nach."
    change_icons: ClassVar[dict[str, str]] = {}

    def header(self, data: dict, owner: str) -> tuple[str, str]:
        label = discord.utils.escape_markdown(str(data.get("template_label") or "Generisch"))
        details = f"**Suchender:** {owner}\n**Vorlage:** {label}\n\n"
        if data.get("notes"):
            details += f"**Notiz:** {data['notes']}\n\n"
        return data.get("title") or "Gruppensuche", details

    def member(self, data: dict, uid: int, mention: str, prefix: str) -> str:
        return mention

    def change_title(self, data: dict) -> tuple[str, str]:
        return MUHKUH_EMOJI, data.get("title") or "Gruppensuche"

    def validate(self, action: str, values: dict) -> None:
        if values:
            raise RegistrationError("Diese Anmeldung benötigt keine weiteren Angaben.")

    def update_member(self, data: dict, uid: int, prefix: str, values: dict) -> str | None:
        return None

    def remove_member(self, data: dict, uid: int) -> None:
        pass
