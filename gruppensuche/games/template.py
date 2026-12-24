from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .rules import GameRules

if TYPE_CHECKING:
    import discord

    from ..base import SearchCog


@dataclass
class CreationSession:
    """Gemeinsame Sitzungsdaten bis zur Veröffentlichung."""

    user_id: int
    guild_id: int
    wizard_interaction: discord.Interaction | None = field(default=None, kw_only=True)
    submitted: bool = field(default=False, kw_only=True)


@dataclass(frozen=True, slots=True)
class SearchTemplate:
    """Einfaches Suchformular für ein Spiel oder eine Aktivität."""

    key: str
    label: str
    title_label: str = "Titel der Gruppe"
    placeholder: str = "Was möchtest du gemeinsam spielen?"
    default_slots: int = 5
    max_slots: int | None = None
    activity_label: str | None = None

    def __post_init__(self):
        if not (1 <= len(self.key) <= 100 and 1 <= len(self.label) <= 100):
            raise ValueError("Die Vorlage braucht einen kurzen Schlüssel und Namen.")
        if not 1 <= len(self.title_label) <= 45 or len(self.placeholder) > 100:
            raise ValueError("Die Texte der Vorlage passen nicht in das Discord-Formular.")
        if self.activity_label is not None and not 1 <= len(self.activity_label) <= 45:
            raise ValueError("Ungültige Beschriftung der Aktivität.")
        if not 1 <= self.default_slots <= 999999 or (
            self.max_slots is not None and self.default_slots > self.max_slots
        ):
            raise ValueError("Ungültige Vorgabe für die Gruppengröße.")

    def draft(self, game: Game, activity: str, title: str, raw: str, notes: str) -> dict:
        title = " ".join(title.split())
        if not title:
            raise ValueError("Bitte gib einen Titel ein.")
        name = " ".join(activity.split()) or game.label
        if not self.activity_label:
            name = f"{game.label} – {self.label}"

        value = raw.strip()
        if not value.isdecimal() or len(value) > 6 or int(value) < 1:
            raise ValueError("Bitte gib die Anzahl der Plätze als positive ganze Zahl ein.")
        slots = int(value)
        if self.max_slots is not None and slots > self.max_slots:
            raise ValueError(f"Für diese Vorlage sind höchstens {self.max_slots} Plätze möglich.")
        return {
            "category": "quick",
            "game_key": game.key,
            "content_key": self.key,
            "template_label": name,
            "title": title,
            "notes": notes.strip(),
            "max_players": slots,
            "participants": [],
        }


@dataclass(frozen=True, slots=True)
class Game:
    key: str
    label: str
    description: str
    templates: tuple[SearchTemplate, ...] = ()
    rules: GameRules = field(default_factory=GameRules, kw_only=True)
    open_wizard: (
        Callable[[SearchCog, discord.Interaction, CreationSession], Awaitable[None]] | None
    ) = None

    def __post_init__(self):
        if not (
            1 <= len(self.key) <= 100
            and 1 <= len(self.label) <= 100
            and len(self.description) <= 100
        ):
            raise ValueError("Ungültige Spielauswahl.")
        if bool(self.templates) == (self.open_wizard is not None):
            raise ValueError(f"{self.label} braucht entweder Vorlagen oder einen Assistenten.")
        if len(self.templates) > 25 or len({t.key for t in self.templates}) != len(self.templates):
            raise ValueError("Pro Spiel sind bis zu 25 unterschiedliche Vorlagen möglich.")


def catalogue(*games: Game) -> dict[str, Game]:
    result = {game.key: game for game in games}
    if not 1 <= len(games) <= 25 or len(result) != len(games):
        raise ValueError("Die Spielauswahl benötigt 1 bis 25 unterschiedliche Einträge.")
    categories = [key for game in games for key in game.rules.legacy_categories]
    if len(set(categories)) != len(categories):
        raise ValueError("Eine bisherige Kategorie darf nur einem Spiel zugeordnet sein.")
    return result
