from __future__ import annotations

from typing import TYPE_CHECKING

import discord

from .games.bdo.altar import _build_altar_values_embed
from .modals import open_ap_form

if TYPE_CHECKING:
    from .base import SearchCog


class ConfirmView(discord.ui.View):
    def __init__(self, cog: SearchCog, message_id: int, action: str, user_id: int):
        super().__init__(timeout=30)
        self.cog = cog
        self.message_id = message_id
        self.action = action  # "close" | "delete"
        self.user_id = user_id

        if action == "close":
            self.text = (
                "Möchtest du diese Suche wirklich schließen?\n"
                "Danach sind keine Anmeldungen/Pings mehr möglich (du kannst sie später wieder öffnen)."
            )
            confirm_label = "🔒 Ja, schließen"
        else:
            self.text = (
                "Möchtest du diese Suche wirklich endgültig löschen?\n"
                "⚠️ Dieser Vorgang kann nicht rückgängig gemacht werden."
            )
            confirm_label = "🗑 Ja, endgültig löschen"

        confirm_btn = discord.ui.Button(label=confirm_label, style=discord.ButtonStyle.danger)
        cancel_btn = discord.ui.Button(label="❌ Abbrechen", style=discord.ButtonStyle.secondary)

        confirm_btn.callback = self._confirm
        cancel_btn.callback = self._cancel

        self.add_item(confirm_btn)
        self.add_item(cancel_btn)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await self.cog._ephemeral_notice(interaction, "Das kannst nur du bedienen.")
            return False
        return True

    async def _safe_edit_self(
        self, interaction: discord.Interaction, content: str, view: discord.ui.View | None = None
    ):
        if interaction.response.is_done():
            await interaction.edit_original_response(content=content, view=view)
        else:
            await interaction.response.edit_message(content=content, view=view)

    async def _cancel(self, interaction: discord.Interaction):
        await self._safe_edit_self(interaction, "Abgebrochen.", view=None)

    async def _confirm(self, interaction: discord.Interaction):
        await self._safe_edit_self(interaction, "Suche wird aktualisiert…")
        if self.action == "close":
            success = await self.cog.posts.set_closed(interaction, self.message_id, closed=True)
            result = "Suche wurde geschlossen."
        else:
            success = await self.cog.posts.delete_search(interaction, self.message_id)
            result = "Suche wurde gelöscht."
        await self._safe_edit_self(
            interaction, result if success else "⚠️ Aktion nicht abgeschlossen."
        )


class PublicPostView(discord.ui.View):
    def __init__(self, cog: SearchCog, message_id: int, *, category: str | None = None):
        super().__init__(timeout=None)
        self.cog = cog
        self.message_id = message_id
        self.category = (category or "").lower()

        join_btn = discord.ui.Button(
            label="Ich bin dabei",
            emoji="✅",
            style=discord.ButtonStyle.success,
            row=0,
            custom_id=f"gst:join:{message_id}",
        )

        leave_btn = discord.ui.Button(
            label="Abmelden",
            emoji="⛔",
            style=discord.ButtonStyle.danger,
            row=0,
            custom_id=f"gst:leave:{message_id}",
        )
        reservist_btn = discord.ui.Button(
            label="Reservist",
            emoji="🟨",
            style=discord.ButtonStyle.primary,
            row=0,
            custom_id=f"gst:reservist:{message_id}",
        )
        ping_part_btn = discord.ui.Button(
            label="Ping Teilnehmer",
            emoji="📣",
            style=discord.ButtonStyle.secondary,
            row=1,
            custom_id=f"gst:pingparts:{message_id}",
        )
        ping_part_btn.callback = self._on_ping_participants
        self.add_item(ping_part_btn)

        ping_type_btn = discord.ui.Button(
            label="Ping",
            emoji="🔔",
            style=discord.ButtonStyle.secondary,
            row=1,
            custom_id=f"gst:pingtype:{message_id}",
        )

        ping_wait_btn = discord.ui.Button(
            label="Ping Reservisten",
            emoji="🔔",
            style=discord.ButtonStyle.secondary,
            row=1,
            custom_id=f"gst:pingwait:{message_id}",
        )

        edit_btn = discord.ui.Button(
            label="Bearbeiten",
            emoji="✏️",
            style=discord.ButtonStyle.secondary,
            row=2,
            custom_id=f"gst:edit:{message_id}",
        )

        close_btn = discord.ui.Button(
            label="Schließen",
            emoji="🔒",
            style=discord.ButtonStyle.secondary,
            row=2,
            custom_id=f"gst:close:{message_id}",
        )

        delete_btn = discord.ui.Button(
            label="Löschen",
            emoji="🗑️",
            style=discord.ButtonStyle.secondary,
            row=2,
            custom_id=f"gst:delete:{message_id}",
        )

        join_btn.callback = self._on_join
        leave_btn.callback = self._on_leave
        reservist_btn.callback = self._on_reservist
        ping_type_btn.callback = self._on_ping_type
        ping_wait_btn.callback = self._on_ping_wait
        edit_btn.callback = self._on_edit
        close_btn.callback = self._on_close
        delete_btn.callback = self._on_delete

        self.add_item(join_btn)
        self.add_item(leave_btn)
        self.add_item(reservist_btn)
        if self.category == "altar":
            altar_values_btn = discord.ui.Button(
                label="Altar-Werte",
                emoji="📘",
                style=discord.ButtonStyle.secondary,
                row=0,
                custom_id=f"gst:altarvalues:{message_id}",
            )
            altar_values_btn.callback = self._on_altar_values
            self.add_item(altar_values_btn)
        self.add_item(ping_type_btn)
        self.add_item(ping_wait_btn)
        self.add_item(edit_btn)
        self.add_item(close_btn)
        self.add_item(delete_btn)

    async def _ensure_owner_or_mod(self, interaction: discord.Interaction) -> dict | None:
        data = await self.cog._get_search(self.message_id)
        if data is None:
            await self.cog._ephemeral_notice(interaction, "Diese Suche existiert nicht mehr.")
            return None

        if not self.cog.can_manage(interaction, data):
            await self.cog._ephemeral_notice(
                interaction, "Das darf nur der Ersteller (oder Admin/Offizier)."
            )
            return None

        return data

    async def _registration(self, interaction: discord.Interaction, *, reserve: bool):
        data = await self.cog._get_search(self.message_id)
        if not data or data.get("is_closed"):
            await self.cog._ephemeral_notice(
                interaction, "Diese Suche ist geschlossen oder nicht mehr vorhanden."
            )
            return
        previous = "participants" if reserve else "reservists"
        if interaction.user.id in data.get(previous, []):
            await self.cog.participation.change(
                interaction, self.message_id, "reserve" if reserve else "activate"
            )
            return
        await open_ap_form(self.cog, interaction, data, "join_reserve" if reserve else "join")

    async def _on_join(self, interaction: discord.Interaction):
        await self._registration(interaction, reserve=False)

    async def _on_reservist(self, interaction: discord.Interaction):
        await self._registration(interaction, reserve=True)

    async def _on_leave(self, interaction: discord.Interaction):
        if not interaction.guild:
            return

        await self.cog.participation.change(interaction, self.message_id, "leave")

    async def _on_altar_values(self, interaction: discord.Interaction):
        data = await self.cog._get_search(self.message_id)
        if data is None:
            await self.cog._ephemeral_notice(interaction, "Diese Suche existiert nicht mehr.")
            return

        if str(data.get("category", "")).lower() != "altar":
            await self.cog._ephemeral_notice(
                interaction, "Die Altar-Wertetabelle ist nur für Altar des Blutes verfügbar."
            )
            return

        embed = _build_altar_values_embed(
            title="🩸 Gruppensuche – Altar-Werte",
        )
        await self.cog._ephemeral_notice(interaction, embed=embed, ephemeral=True)

    async def _on_ping_participants(self, interaction: discord.Interaction):
        await self.cog.notifications.ping(interaction, self.message_id, "participants")

    async def _on_ping_type(self, interaction: discord.Interaction):
        await self.cog.notifications.ping(interaction, self.message_id, "type")

    async def _on_ping_wait(self, interaction: discord.Interaction):
        await self.cog.notifications.ping(interaction, self.message_id, "wait")

    async def _on_edit(self, interaction: discord.Interaction):
        if not interaction.guild:
            return

        await self.cog.edits.start_edit_flow(interaction, self.message_id)

    async def _on_close(self, interaction: discord.Interaction):
        data = await self._ensure_owner_or_mod(interaction)
        if not data:
            return
        v = ConfirmView(self.cog, self.message_id, "close", interaction.user.id)
        await self.cog._ephemeral_notice(interaction, v.text, view=v)

    async def _on_delete(self, interaction: discord.Interaction):
        data = await self._ensure_owner_or_mod(interaction)
        if not data:
            return
        v = ConfirmView(self.cog, self.message_id, "delete", interaction.user.id)
        await self.cog._ephemeral_notice(interaction, v.text, view=v)


class ClosedPostView(discord.ui.View):
    def __init__(self, cog: SearchCog, message_id: int):
        super().__init__(timeout=None)
        self.cog = cog
        self.message_id = message_id

        open_btn = discord.ui.Button(
            label="Öffnen",
            style=discord.ButtonStyle.success,
            row=0,
            custom_id=f"gst:open:{message_id}",
        )
        open_btn.callback = self._on_open
        self.add_item(open_btn)

    async def _on_open(self, interaction: discord.Interaction):
        await self.cog.posts.set_closed(interaction, self.message_id, closed=False)
