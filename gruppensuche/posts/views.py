from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

import discord

if TYPE_CHECKING:
    from ..base import SearchCog

    class ButtonCallback(Protocol):
        async def __call__(self, interaction: discord.Interaction) -> None: ...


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


class ManagedPostView(discord.ui.View):
    def __init__(self, cog: SearchCog, message_id: int):
        super().__init__(timeout=None)
        self.cog = cog
        self.message_id = message_id

    def _button(
        self,
        key: str,
        label: str,
        emoji: str | None,
        callback: ButtonCallback,
        row: int,
        style: discord.ButtonStyle = discord.ButtonStyle.secondary,
    ):
        button = discord.ui.Button(
            label=label,
            emoji=emoji,
            style=style,
            row=row,
            custom_id=f"gst:{key}:{self.message_id}",
        )
        button.callback = callback
        self.add_item(button)

    def add_delete_button(self):
        self._button("delete", "Löschen", "🗑", self._on_delete, 2, discord.ButtonStyle.danger)

    async def _ensure_owner_or_mod(self, interaction: discord.Interaction) -> dict | None:
        data = await self.cog._get_search(self.message_id)
        if data is None:
            await self.cog._ephemeral_notice(interaction, "Diese Suche existiert nicht mehr.")
            return None

        if not self.cog.can_manage(interaction, data):
            await self.cog._ephemeral_notice(interaction, "Du darfst diese Suche nicht verwalten.")
            return None

        return data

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


class PublicPostView(ManagedPostView):
    def __init__(self, cog: SearchCog, message_id: int, data: dict):
        super().__init__(cog, message_id)
        self.add_participation_buttons(data)
        self._button("close", "Schließen", "🔒", self._on_close, 2)
        self.add_delete_button()

    def add_participation_buttons(self, data: dict):
        self.add_join_leave("Beitreten", "Verlassen")

    def add_join_leave(self, join: str, leave: str):
        self._button("join", join, "✅", self._on_join, 0, discord.ButtonStyle.success)
        self._button("leave", leave, "⛔", self._on_leave, 0, discord.ButtonStyle.danger)

    async def _on_join(self, interaction: discord.Interaction):
        await self.cog.participation.change(interaction, self.message_id, "join")

    async def _on_leave(self, interaction: discord.Interaction):
        if not interaction.guild:
            return

        await self.cog.participation.change(interaction, self.message_id, "leave")


class ClosedPostView(ManagedPostView):
    def __init__(self, cog: SearchCog, message_id: int, *, allow_delete: bool = False):
        super().__init__(cog, message_id)

        self._button("open", "Öffnen", None, self._on_open, 0, discord.ButtonStyle.success)
        if allow_delete:
            self.add_delete_button()

    async def _on_open(self, interaction: discord.Interaction):
        await self.cog.posts.set_closed(interaction, self.message_id, closed=False)
