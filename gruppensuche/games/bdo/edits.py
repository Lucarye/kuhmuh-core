from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

import discord

from ...core.access import _is_admin_only, _member_from_interaction
from ...core.roster import fill_vacancies
from ...core.timing import _format_day, _now_local
from .altar import _fmt_altar_stage
from .categories import _allowed_party_range
from .helpers import _boss_name, _normalize_atoraxxion_runs
from .session import Step, WizardSession
from .settings import ATORAXXION_DUNGEONS, MEMBER_FIELDS
from .wizard.edit_menu import EditMenuView
from .wizard.modals import open_ap_form

if TYPE_CHECKING:
    from .wizard import Wizard


def _bosses(runs: dict) -> str:
    return (
        ", ".join(_boss_name(key) + (" (2x)" if count >= 2 else "") for key, count in runs.items())
        or "—"
    )


def _dungeons(keys: list[str]) -> str:
    if len(keys) == len(ATORAXXION_DUNGEONS):
        return "Kompletter Run"
    return ", ".join(label for key, label in ATORAXXION_DUNGEONS if key in keys) or "—"


def _day(value: object) -> str:
    try:
        return _format_day(dt.date.fromisoformat(str(value)))
    except ValueError:
        return str(value or "—")


def apply_changes(data: dict, session: WizardSession, step: str, *, allow_one: bool) -> list[dict]:
    """Ändert nur Felder des aktuellen Schritts und beschreibt die tatsächlichen Änderungen."""
    category = data.get("category")
    changes = []

    def change(field, value, label, *, key=None, display=str):
        old = data.get(field)
        if value is None or value == old:
            return
        changes.append(
            {
                "key": key or field,
                "label": label,
                "old": display(old) if old is not None else "—",
                "new": display(value),
            }
        )
        data[field] = value

    if step == Step.DAY:
        change("day_date_iso", session.day_date_iso, "Tag", key="day", display=_day)
    elif step == Step.PARTY:
        low, high = _allowed_party_range(category or "")
        size = session.max_players or 0
        if not (1 if allow_one else low) <= size <= high:
            raise ValueError("Ungültige Teilnehmerzahl.")
        if size < len(data.get("participants") or []):
            raise ValueError("Die Gruppe darf nicht kleiner als die aktuelle Teilnehmerzahl sein.")
        change("max_players", size, "Max. Teilnehmer")
        fill_vacancies(data, MEMBER_FIELDS)
    elif step == Step.DETAILS:
        if category == "pilafe":
            change("scroll_amount", session.scroll_amount, "Menge")
        change("duration_text", session.duration_text, "Geplante Dauer", key="duration")
        change("start_text", session.start_text, "Startzeit", key="start")
        label = "Gewünschte AP" if category in ("atoraxxion", "altar") else "Anforderung AK/VK"
        change("req_text", session.req_text, label, key="req")
        change("notes", session.notes, "Notiz")
    elif step == Step.BOSSES and category == "muhhelfer":
        if not session.boss_runs or sum(session.boss_runs.values()) > 5:
            raise ValueError("Bitte wähle zwischen einem und fünf Boss-Runs.")
        change("boss_runs", dict(session.boss_runs), "Bosse", key="bosses", display=_bosses)
    elif step == Step.ATORAXXION_RUNS and category == "atoraxxion":
        runs = _normalize_atoraxxion_runs({"atoraxxion_runs": session.atoraxxion_runs})
        if not runs:
            raise ValueError("Bitte wähle mindestens einen Dungeon aus.")
        data["atoraxxion_runs"] = _normalize_atoraxxion_runs(data)
        change("atoraxxion_runs", runs, "Atoraxxion Auswahl", display=_dungeons)
    elif step == Step.ALTAR_STEP and category == "altar":
        if not all(
            1 <= (stage or 0) <= 24
            for stage in (session.altar_cleared_step, session.altar_target_step)
        ):
            raise ValueError("Bitte wähle beide Altar-Stufen zwischen 1 und 24.")
        change(
            "altar_cleared_step",
            session.altar_cleared_step,
            "Eigene Altar-Stufe",
            display=_fmt_altar_stage,
        )
        change(
            "altar_target_step", session.altar_target_step, "Ziel-Stufe", display=_fmt_altar_stage
        )
        owner = data.get("owner_id")
        if owner:
            field = (
                "reservist_altar_stage"
                if owner in (data.get("reservists") or [])
                else "participant_altar_stage"
            )
            data.setdefault(field, {})[str(owner)] = session.altar_cleared_step
    else:
        raise ValueError("Diese Änderung ist für die Suche nicht verfügbar.")

    if any(entry["key"] in ("day", "start") for entry in changes):
        data["start_reference"] = int(_now_local().timestamp())
        data.setdefault("reminders", {}).pop("start_30m", None)
        data["auto_closed_at"] = 0
    return changes


class Edits:
    def __init__(self, wizard: Wizard):
        self.wizard = wizard
        self.cog = wizard.cog

    async def open_owner_edit_menu(
        self, interaction: discord.Interaction, message_id: int, data: dict
    ):
        session = WizardSession(
            user_id=interaction.user.id,
            guild_id=interaction.guild_id or 0,
            mode="edit",
            edit_message_id=message_id,
            current_step=Step.EDIT_MENU,
            category=str(data.get("category") or ""),
            day_date_iso=str(data.get("day_date_iso") or ""),
            difficulty=str(data.get("difficulty") or "")
            if str(data.get("category")) == "muhhelfer"
            else None,
            boss_runs=dict(data.get("boss_runs") or {}),
            spot_key=str(data.get("spot_key") or "")
            if str(data.get("category")) == "spots"
            else None,
            olun_tier=str(data.get("olun_tier") or "")
            if str(data.get("spot_key")) == "olun"
            else None,
            max_players=int(data.get("max_players", 2)),
            scroll_amount=str(data.get("scroll_amount") or "")
            if str(data.get("category")) == "pilafe"
            else None,
            duration_text=data.get("duration_text"),
            start_text=data.get("start_text"),
            req_text=data.get("req_text"),
            notes=data.get("notes"),
            own_ap=str(data.get("owner_ap") or "") or None,
            atoraxxion_runs=list(_normalize_atoraxxion_runs(data)),
            altar_cleared_step=int(data.get("altar_cleared_step"))
            if data.get("altar_cleared_step") is not None
            else None,
            altar_target_step=int(data.get("altar_target_step"))
            if data.get("altar_target_step") is not None
            else None,
        )

        self.wizard.remember_wizard_interaction(session, interaction)

        view = EditMenuView(self.wizard, session, data)
        embed = view.embed()

        if interaction.response.is_done():
            await interaction.followup.send(embed=embed, view=view, ephemeral=True)
        else:
            await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    async def start_edit_flow(
        self, interaction: discord.Interaction, message_id: int, data: dict | None = None
    ):
        if data is None:
            data = await self.cog._get_search(message_id)

        if data is None:
            await self.cog._ephemeral_notice(
                interaction, "Diese Suche existiert nicht mehr.", ephemeral=True
            )
            return
        self.cog._log(
            "info",
            "EDIT",
            "edit flow started",
            message_id=message_id,
            user_id=interaction.user.id,
        )
        if self.cog.can_manage(interaction, data):
            await self.open_owner_edit_menu(interaction, message_id, data)
            return

        await open_ap_form(self.cog, interaction, data, "adjust")

    async def send_edit_menu(self, interaction: discord.Interaction, session: WizardSession):
        if not session.edit_message_id:
            await self.cog._ephemeral_notice(interaction, "Edit-Session ungültig.", ephemeral=True)
            return

        data = await self.cog._get_search(session.edit_message_id)
        if data is None:
            await self.cog._ephemeral_notice(interaction, "Diese Suche existiert nicht mehr.")
            return

        session.current_step = Step.EDIT_MENU
        view = EditMenuView(self.wizard, session, data)
        msg = getattr(interaction, "message", None)
        if msg is None:
            try:
                if interaction.response.is_done():
                    await interaction.followup.send(embed=view.embed(), view=view, ephemeral=True)
                else:
                    await interaction.response.send_message(
                        embed=view.embed(), view=view, ephemeral=True
                    )
            except Exception as exc:
                self.cog._log(
                    "warning",
                    "WIZARD_UI",
                    "edit menu reopen fell back to fresh ephemeral send failed",
                    user_id=interaction.user.id,
                    step=session.current_step,
                    error=type(exc).__name__,
                )
                base = session.wizard_interaction or interaction
                await self.cog._edit_or_send_ephemeral(base, view.embed(), view)
            return

        await self.cog._edit_or_send_ephemeral(interaction, view.embed(), view)

    async def apply(self, interaction: discord.Interaction, session: WizardSession, step: str):
        mid = session.edit_message_id
        if not mid or session.user_id != interaction.user.id:
            await self.cog._ephemeral_notice(
                interaction, "❌ Keine Berechtigung oder Suche nicht gefunden."
            )
            return
        if not interaction.response.is_done():
            await interaction.response.defer(ephemeral=True)
        async with self.cog._lock_for(mid):
            data = await self.cog._get_search(mid)
            if not data or data.get("is_closed") or not self.cog.can_manage(interaction, data):
                await self.cog._ephemeral_notice(
                    interaction, "Diese Suche ist geschlossen oder nicht mehr vorhanden."
                )
                return
            member = _member_from_interaction(interaction)
            try:
                changes = apply_changes(
                    data, session, step, allow_one=bool(member and _is_admin_only(member))
                )
            except ValueError as exc:
                await self.cog._ephemeral_notice(interaction, str(exc))
                return
            if changes:
                self.cog.notifications.schedule_edit_notify(mid, data, changes)
                await self.cog._save_search(data)
        if changes:
            await self.cog._refresh_search(data)
            self.cog._log(
                "info",
                "EDIT",
                "Suche aktualisiert",
                message_id=mid,
                step=step,
                user_id=interaction.user.id,
            )
        await self.send_edit_menu(interaction, session)
