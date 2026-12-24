from __future__ import annotations

import time
from typing import TYPE_CHECKING

import discord

from ..games import game_for
from ..games.rules import RegistrationError
from ..settings import GUILD_ID
from .roster import Position, fill_vacancies, is_full, place, position

if TYPE_CHECKING:
    from ..base import SearchCog


def _destination(
    data: dict, current: Position | None, action: str, manual_reserve: bool
) -> Position | None:
    if data.get("is_closed"):
        raise RegistrationError("Diese Suche ist geschlossen.")
    if not manual_reserve:
        if action not in ("join", "leave"):
            raise RegistrationError("Diese Aktion ist für freie Suchen nicht verfügbar.")
        if action == "join" and current is not None:
            raise RegistrationError("Du bist bereits eingetragen.")

    if action in ("leave", "adjust"):
        if current is None:
            raise RegistrationError("Du bist nicht eingetragen.")
        return current if action == "adjust" else None
    if action in ("reserve", "join_reserve"):
        if action == "reserve" and current != Position.ACTIVE:
            raise RegistrationError("Du bist nicht als aktiver Teilnehmer eingetragen.")
        return Position.VOLUNTEER
    if action in ("join", "activate"):
        if action == "activate" and current not in (Position.WAITING, Position.VOLUNTEER):
            raise RegistrationError("Du bist nicht als Reservist eingetragen.")
        if current == Position.ACTIVE or not is_full(data):
            return Position.ACTIVE
        if current == Position.WAITING:
            raise RegistrationError(
                "Du stehst bereits auf der Warteliste und rückst automatisch nach."
            )
        return Position.WAITING
    raise ValueError(f"Unbekannte Aktion {action}")


def update_registration(data: dict, uid: int, action: str, **values) -> str:
    game = game_for(data)
    if game is None:
        raise RegistrationError("Dieses Spiel ist nicht verfügbar.")
    rules = game.rules
    current = position(data, uid)
    target = _destination(data, current, action, rules.manual_reserve)
    rules.validate(action, values)
    if current != target:
        place(data, uid, target, rules.member_fields)
        if current == Position.ACTIVE:
            fill_vacancies(data, rules.member_fields)
    if target is None:
        rules.remove_member(data, uid)
        return "✅ Du wurdest abgemeldet."

    prefix = "participant" if target == Position.ACTIVE else "reservist"
    warning = rules.update_member(data, uid, prefix, values)
    if current == target:
        result = "✅ Deine Werte wurden aktualisiert."
    elif target == Position.WAITING:
        result = "🟨 Die Gruppe ist voll. Du stehst auf der Warteliste und rückst automatisch nach."
    elif target == Position.VOLUNTEER:
        result = "🟨 Du bist freiwilliger Reservist und rückst nicht automatisch nach."
    else:
        result = "✅ Du bist jetzt aktiver Teilnehmer."
    return f"{result}\n{warning}" if warning else result


class Participation:
    def __init__(self, cog: SearchCog):
        self.cog = cog
        self._recent: dict[tuple[str, int, int], float] = {}

    def _is_duplicate(self, action: str, user_id: int, message_id: int) -> bool:
        # Mehrfachklicks auf dieselbe Aktion für 2,5 Sekunden abfangen.
        now = time.monotonic()
        self._recent = {key: expiry for key, expiry in self._recent.items() if expiry > now}
        key = (action, user_id, message_id)
        if key in self._recent:
            return True
        self._recent[key] = now + 2.5
        return False

    async def change(
        self,
        interaction: discord.Interaction,
        message_id: int,
        action: str,
        **values,
    ):
        if interaction.guild_id != GUILD_ID:
            await self.cog._ephemeral_notice(interaction, "❌ Ungültiger Server.")
            return
        uid = interaction.user.id
        if self._is_duplicate(action, uid, message_id):
            await self.cog._ephemeral_notice(
                interaction, "⏳ Deine letzte Änderung wird bereits verarbeitet."
            )
            return
        if not interaction.response.is_done():
            await interaction.response.defer(ephemeral=True)
        async with self.cog._lock_for(message_id):
            data = await self.cog._get_search(message_id)
            if not data:
                await self.cog._ephemeral_notice(interaction, "Diese Suche existiert nicht mehr.")
                return
            try:
                result = update_registration(data, uid, action, **values)
            except RegistrationError as exc:
                await self.cog._ephemeral_notice(interaction, str(exc))
                return
            await self.cog._save_search(data)
        self.cog._log("info", "PARTICIPATION", action, message_id=message_id, user_id=uid)
        self.cog._spawn(self.cog._refresh_search(data))
        await self.cog._ephemeral_notice(interaction, result)
