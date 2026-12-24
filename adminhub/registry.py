from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import discord

PanelPermissionCheck = Callable[[discord.Interaction], bool | Awaitable[bool]]
PanelEmbedBuilder = Callable[[discord.Interaction], discord.Embed | Awaitable[discord.Embed]]
PanelActionCallback = Callable[[discord.Interaction], Awaitable[None]]


@dataclass(frozen=True)
class AdminCommandInfo:
    """Dokumentiert eine Funktion, ohne einen Discord-Command zu registrieren."""

    name: str
    description: str
    usage: str = ""


@dataclass(frozen=True)
class AdminAction:
    """Eine sichtbare Aktion auf der Seite eines Admin-Cogs."""

    key: str
    label: str
    description: str
    callback: PanelActionCallback
    required_check: PanelPermissionCheck | None = None


@dataclass(frozen=True)
class AdminPanel:
    """
    Beschreibt ein einzelnes Modul im Admin-Hub.

    Ein Panel wird von einem migrierten Cog registriert und liefert Titel,
    Kurzbeschreibung sowie eine Funktion zum Aufbau seines Embeds. Die
    fachliche Logik bleibt vollständig im migrierten Cog; der Hub ruft sie
    nur auf und stellt die gemeinsame Navigation bereit.
    """

    key: str
    label: str
    description: str
    build_embed: PanelEmbedBuilder
    commands: tuple[AdminCommandInfo, ...] = ()
    actions: tuple[AdminAction, ...] = ()
    required_check: PanelPermissionCheck | None = None


def panel_for(cog) -> AdminPanel | None:
    if getattr(cog, "ADMIN_HUB_ENABLED", False) is not True:
        return None
    builder = getattr(cog, "get_admin_panel", None)
    return builder() if callable(builder) else None


class AdminPanelRegistry:
    """Verwaltet die im Admin-Hub verfügbaren Panels."""

    def __init__(self) -> None:
        self._panels: dict[str, AdminPanel] = {}

    def register(self, panel: AdminPanel) -> None:
        self._panels[panel.key] = panel

    def unregister(self, key: str) -> None:
        self._panels.pop(key, None)

    def get(self, key: str) -> AdminPanel | None:
        return self._panels.get(key)

    def all(self) -> list[AdminPanel]:
        return sorted(self._panels.values(), key=lambda panel: panel.label.casefold())
