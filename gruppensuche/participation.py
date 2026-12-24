from __future__ import annotations

import time
from typing import TYPE_CHECKING

import discord

from .games.bdo.altar import _altar_ap_warning_for_target
from .games.bdo.helpers import _parse_int_strict, _sync_easter_egg_text
from .settings import GUILD_ID

if TYPE_CHECKING:
    from .base import SearchCog


class RegistrationError(ValueError):
    """Erwartete Ablehnung einer Anmeldung, ohne Änderung am gespeicherten Post."""


def update_registration(
    data: dict, uid: int, action: str, ap: str | None = None, stage: int | None = None
) -> str:
    if data.get("is_closed"):
        raise RegistrationError("Diese Suche ist geschlossen.")
    participants = data.get("participants") or []
    reservists = data.get("reservists") or []
    active = uid in participants
    reserve = uid in reservists
    key = str(uid)

    if action in ("leave", "adjust") and not (active or reserve):
        raise RegistrationError("Du bist nicht eingetragen.")
    if action == "activate" and not reserve:
        raise RegistrationError("Du bist nicht als Reservist eingetragen.")
    if action == "reserve" and not active:
        raise RegistrationError("Du bist nicht als aktiver Teilnehmer eingetragen.")
    if action == "leave":
        for prefix, users in (("participant", participants), ("reservist", reservists)):
            if uid in users:
                users.remove(uid)
            for suffix in ("_ap", "_altar_stage"):
                (data.get(prefix + suffix) or {}).pop(key, None)
        (data.get("easter_egg_texts") or {}).pop(key, None)
        return (
            "✅ Du wurdest als Reservist ausgetragen." if reserve else "✅ Du wurdest abgemeldet."
        )

    if action in ("join", "join_reserve", "adjust"):
        number = _parse_int_strict(ap, allow_negative=True)
        if number is None:
            raise RegistrationError("Bitte nur Zahlen bei AP eintragen (z.B. 301).")
        ap = str(number)
    elif action not in ("activate", "reserve"):
        raise ValueError(f"Unbekannte Aktion {action}")

    if action == "adjust":
        to_reserve = reserve and not active
    else:
        to_reserve = action in ("join_reserve", "reserve")
    target = reservists if to_reserve else participants
    other = participants if to_reserve else reservists
    prefix = "reservist" if to_reserve else "participant"
    source = "participant" if to_reserve else "reservist"
    already_registered = uid in target

    if not to_reserve and not active and len(participants) >= int(data.get("max_players", 2)):
        if reserve:
            raise RegistrationError(
                "ℹ️ Die Gruppe ist aktuell voll. Du bleibst als Reservist eingetragen."
            )
        raise RegistrationError(
            "ℹ️ Die Gruppe ist voll. Nutze den 🟨 Reservist-Button, wenn du einspringen möchtest."
        )
    if not already_registered:
        target.append(uid)
    if uid in other:
        other.remove(uid)
        for suffix in ("_ap", "_altar_stage"):
            value = (data.get(source + suffix) or {}).pop(key, None)
            if value is not None:
                data.setdefault(prefix + suffix, {})[key] = value

    data["participants"] = participants
    data["reservists"] = reservists
    if ap is not None:
        data.setdefault(prefix + "_ap", {})[key] = ap
        if data.get("owner_id") == uid:
            data["owner_ap"] = ap
        _sync_easter_egg_text(data, uid, ap)
    if stage is not None and data.get("category") == "altar":
        data.setdefault(prefix + "_altar_stage", {})[key] = stage
        if data.get("owner_id") == uid:
            data["altar_cleared_step"] = stage

    if already_registered:
        result = (
            "✅ Reservisten-Werte aktualisiert."
            if to_reserve
            else "✅ AP aktualisiert (Teilnehmer)."
        )
    elif to_reserve:
        result = "🟨 Du bist jetzt als Reservist eingetragen."
    else:
        result = "✅ Du bist jetzt aktiver Teilnehmer."
    if data.get("category") == "altar" and ap is not None:
        warning = _altar_ap_warning_for_target(data.get("altar_target_step"), ap)
        if warning:
            result += f"\n\n{warning}"
    return result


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
        ap: str | None = None,
        stage: int | None = None,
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
                result = update_registration(data, uid, action, ap, stage)
            except RegistrationError as exc:
                await self.cog._ephemeral_notice(interaction, str(exc))
                return
            await self.cog._save_search(data)
        self.cog._log("info", "PARTICIPATION", action, message_id=message_id, user_id=uid)
        self.cog._spawn(self.cog._refresh_search(data))
        await self.cog._ephemeral_notice(interaction, result)
