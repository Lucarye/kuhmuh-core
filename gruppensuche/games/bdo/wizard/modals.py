from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

import discord

from ..categories import build_draft
from ..helpers import _fmt_thousands_de, _parse_int_strict
from ..session import Step, WizardSession

if TYPE_CHECKING:
    from ....base import SearchCog
    from . import Wizard


class DetailsModal(discord.ui.Modal):
    def __init__(self, wizard: Wizard, session: WizardSession, defaults: dict | None = None):
        super().__init__(title="Details zur Gruppensuche")
        self.wizard = wizard
        self.cog = wizard.cog
        self.session = session
        self.defaults = defaults or {}
        if session.mode == "create":
            self.own_ap = discord.ui.TextInput(
                label="Deine AP",
                placeholder="z.B. 301",
                required=True,
                default=session.own_ap or "",
                max_length=10,
            )
            self.add_item(self.own_ap)

        is_pilafe = session.category == "pilafe"

        current_amount = self.defaults.get("scroll_amount") if is_pilafe else ""
        current_duration = self.defaults.get("duration_text") or ""
        current_start = self.defaults.get("start_text") or ""
        current_req = self.defaults.get("req_text") or self.defaults.get("req_default") or ""
        current_notes = self.defaults.get("notes") or ""

        self.scroll_amount = discord.ui.TextInput(
            label="Menge an Schriftrollen",
            placeholder="z.B. 1000",
            required=is_pilafe and session.mode == "create",
            max_length=30,
            default=_fmt_thousands_de(current_amount)
            if str(current_amount or "").strip()
            else None,
        )
        self.duration_text = discord.ui.TextInput(
            label="Geplante Dauer",
            placeholder="z.B. 30min, 90min, 2h",
            required=False,
            max_length=60,
            default=str(current_duration) if current_duration else None,
        )
        self.start_text = discord.ui.TextInput(
            label="Startzeit",
            placeholder="z.B. jetzt, 20Uhr, später",
            required=False,
            max_length=60,
            default=str(current_start) if current_start else None,
        )
        req_default_value = None
        if session.mode == "edit":
            existing_req = str(self.defaults.get("req_text") or "").strip()
            if existing_req:
                req_default_value = existing_req

        cat = (session.category or "").lower()
        is_altar_create = cat == "altar" and session.mode == "create"

        req_label = "Gewünschte AK/VK (optional)"
        req_placeholder = f"Empfohlen: {current_req}" if current_req else "z.B. 370+ AP / 440+ VK"

        if cat in ("atoraxxion", "altar"):
            req_label = "Gewünschte AP (optional)"
            req_placeholder = (
                "z.B. 300+ (oder 301+)" if not current_req else f"Empfohlen: {current_req}"
            )

        self.req_text = discord.ui.TextInput(
            label=req_label,
            placeholder=req_placeholder,
            required=False,
            max_length=60,
            default=req_default_value,
        )

        self.notes = discord.ui.TextInput(
            label="Optionale Notizen",
            placeholder="Gear, Anforderungen, Sonstiges",
            required=False,
            style=discord.TextStyle.paragraph,
            max_length=400,
            default=str(current_notes) if current_notes else None,
        )

        if is_pilafe:
            self.add_item(self.scroll_amount)
            self.add_item(self.duration_text)
            self.add_item(self.start_text)
            self.add_item(self.notes)
        else:
            if not is_altar_create:
                self.add_item(self.duration_text)
            self.add_item(self.start_text)
            self.add_item(self.req_text)
            self.add_item(self.notes)

    async def on_submit(self, interaction: discord.Interaction):

        def _invalid_number(msg: str):
            return interaction.response.send_message(
                msg,
                ephemeral=True,
                view=_ReopenModalView(
                    lambda: type(self)(self.wizard, self.session, defaults=self.defaults)
                ),
            )

        own_ap_val = self.own_ap.value.strip() if hasattr(self, "own_ap") else ""

        if self.session.mode == "create" and not own_ap_val:
            await _invalid_number("❌ **AP ist Pflicht.** Bitte nur Zahlen eintragen (z.B. `301`).")
            return

        if own_ap_val:
            ap_int = _parse_int_strict(own_ap_val, allow_negative=True)
            if ap_int is None:
                await _invalid_number("❌ **AP ungültig.** Beispiele: `300`, `432`, `250`, ...")
                return
            self.session.own_ap = str(ap_int)

        if self.session.category == "pilafe":
            raw = self.scroll_amount.value.strip()

            if self.session.mode == "create" and not raw:
                await _invalid_number("❌ **Bei Pila Fe ist die Menge Pflicht.**")
                return

            if raw:
                amt = _parse_int_strict(raw)
                if amt is None:
                    await _invalid_number(
                        "❌ **Menge ungültig.** Erlaubt: `10`, `1.000`, `1 000`, `1,000`."
                    )
                    return
                self.session.scroll_amount = str(amt)

        with contextlib.suppress(discord.InteractionResponded):
            await interaction.response.defer(ephemeral=True)

        duration_val = self.duration_text.value.strip() if hasattr(self, "duration_text") else ""
        start_val = self.start_text.value.strip()
        req_val = self.req_text.value.strip()
        notes_val = self.notes.value.strip()

        if self.session.mode == "create":
            self.session.duration_text = duration_val or None
            self.session.start_text = start_val or None
            self.session.req_text = req_val or None
            self.session.notes = notes_val or None
        else:
            if duration_val != "":
                self.session.duration_text = duration_val
            if start_val != "":
                self.session.start_text = start_val
            if req_val != "":
                self.session.req_text = req_val
            if notes_val != "":
                self.session.notes = notes_val

        if self.session.mode == "create":
            if not isinstance(interaction.user, discord.Member):
                await self.cog._ephemeral_notice(interaction, "❌ Ungültige Sitzung.")
                return
            try:
                draft = build_draft(interaction.user, self.session, self.cog.ping_role_override)
            except ValueError as exc:
                await self.cog._ephemeral_notice(interaction, str(exc))
                return
            await self.cog.posts.create(interaction, self.session, draft=draft)
            return

        await self.wizard.edits.apply(interaction, self.session, Step.DETAILS)


class _ReopenModalView(discord.ui.View):
    def __init__(self, modal_factory, *, timeout: int = 60):
        super().__init__(timeout=timeout)
        self._modal_factory = modal_factory

    @discord.ui.button(label="Eingabe korrigieren", style=discord.ButtonStyle.primary, emoji="✏️")
    async def reopen(self, interaction: discord.Interaction, button: discord.ui.Button):
        await open_modal(interaction, self._modal_factory())


class APModal(discord.ui.Modal):
    """Gemeinsames Formular für Anmeldung, Reserve und Korrekturen."""

    def __init__(
        self,
        cog: SearchCog,
        message_id: int,
        action: str,
        *,
        include_stage: bool,
        current_ap: str | None = None,
        current_stage: str | None = None,
    ):
        super().__init__(title="AP anpassen" if action == "adjust" else "AP bei Anmeldung")
        self.cog = cog
        self.message_id = message_id
        self.action = action
        self.ap = discord.ui.TextInput(
            label="Deine AP",
            placeholder="z.B. 301",
            required=True,
            max_length=16,
            default=current_ap,
        )
        self.add_item(self.ap)
        self.stage = None
        if include_stage:
            self.stage = discord.ui.TextInput(
                label="Deine höchste Altar-Stufe (1-24)",
                placeholder="Nur Zahl eingeben, z.B. 24",
                required=True,
                max_length=4,
                default=current_stage,
            )
            self.add_item(self.stage)

    async def on_submit(self, interaction: discord.Interaction):
        raw = self.ap.value.strip()
        stage = self.stage.value.strip() if self.stage is not None else None
        number = _parse_int_strict(raw, allow_negative=True)
        error = None
        if number is None:
            error = "❌ Bitte eine gültige AP-Zahl eintragen."
        elif stage is not None and (not stage.isdecimal() or not 1 <= int(stage) <= 24):
            error = "❌ Bitte eine Altar-Stufe zwischen 1 und 24 eintragen."
        if error:

            def retry():
                return APModal(
                    self.cog,
                    self.message_id,
                    self.action,
                    include_stage=stage is not None,
                    current_ap=raw,
                    current_stage=stage,
                )

            await interaction.response.send_message(
                error, ephemeral=True, view=_ReopenModalView(retry)
            )
            return
        await self.cog.participation.change(
            interaction,
            self.message_id,
            self.action,
            ap=str(number),
            stage=int(stage) if stage else None,
        )


async def open_ap_form(cog: SearchCog, interaction: discord.Interaction, data: dict, action: str):
    uid = interaction.user.id
    if (
        action == "adjust"
        and uid not in data.get("participants", [])
        and uid not in data.get("reservists", [])
    ):
        await cog._ephemeral_notice(interaction, "Du bist nicht eingetragen.")
        return
    prefix = "reservist" if uid in data.get("reservists", []) else "participant"
    ap = (data.get(prefix + "_ap") or {}).get(str(uid))
    stage = (data.get(prefix + "_altar_stage") or {}).get(str(uid))
    modal = APModal(
        cog,
        int(data["message_id"]),
        action,
        include_stage=data.get("category") == "altar",
        current_ap=str(ap) if ap is not None else None,
        current_stage=str(stage) if stage is not None else None,
    )
    await open_modal(interaction, modal)


async def open_modal(interaction: discord.Interaction, modal: discord.ui.Modal):
    # Nach einer Bestätigung braucht Discord eine neue Button-Interaktion für ein Modal.
    try:
        await interaction.response.send_modal(modal)
    except discord.InteractionResponded:
        await interaction.followup.send(
            "Bitte öffne das Formular erneut.", ephemeral=True, view=_ReopenModalView(lambda: modal)
        )
