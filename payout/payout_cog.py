from __future__ import annotations

import asyncio
import datetime as dt
import re
import unicodedata

import discord
from discord import app_commands
from redbot.core import Config, commands

GUILD_ID = 1198649628787212458
OWNER_ID = 359447597427064833
ADMIN_ROLE_ID = 1198650646786736240
DISPLAY_ROLE_IDS = frozenset(
    {
        1507736702850961438,
        1507737469389635716,
        1507766101465891037,
        1198652039312453723,
        1198651655005159457,
        1204073376071548971,
        1198651056461189220,
        1198654286582788126,
    }
)
PAGE_SIZE = 10


def eligible(member: discord.Member) -> bool:
    return not member.bot and any(role.id in DISPLAY_ROLE_IDS for role in member.roles)


def sort_key(member: discord.Member) -> tuple[str, str, int]:
    name = member.display_name.casefold()
    normalized = unicodedata.normalize("NFKD", name)
    return ("".join(char for char in normalized if not unicodedata.combining(char)), name, member.id)


def authorized(interaction: discord.Interaction) -> bool:
    member = interaction.user
    return (
        interaction.guild_id == GUILD_ID
        and isinstance(member, discord.Member)
        and (member.id == OWNER_ID or any(role.id == ADMIN_ROLE_ID for role in member.roles))
    )


def _counter_line(counters: dict) -> str:
    return (
        f"Nachrichten **{counters.get('messages', 0)}** · "
        f"Reaktionen **{counters.get('reactions', 0)}** · "
        f"Voice-Beitritte **{counters.get('voice', 0)}**"
    )


class PayoutView(discord.ui.View):
    def __init__(
        self, cog: PayoutCog, page: int, total: int, *, restore_page: bool = False
    ) -> None:
        super().__init__(timeout=None)
        self.cog = cog
        self._restore_page = restore_page
        self.set_page(page, total)

    def set_page(self, page: int, total: int) -> None:
        self.page = page
        self.previous.disabled = page <= 0
        self.next.disabled = (page + 1) * PAGE_SIZE >= total

    async def change_page(self, interaction: discord.Interaction, step: int) -> None:
        await interaction.response.defer()
        async with self.cog._panel_lock:
            if self.cog._view is not self:
                await interaction.followup.send(
                    "⚠️ Diese Übersicht wurde durch eine neuere ersetzt.", ephemeral=True
                )
                return
            if self._restore_page:
                message = interaction.message
                footer = message.embeds[0].footer.text if message and message.embeds else None
                match = re.match(r"^Seite (\d+)/(\d+) ·", footer or "")
                if match is None or not 1 <= int(match[1]) <= int(match[2]):
                    await interaction.followup.send(
                        "❌ Die aktuelle Seite ist nicht erkennbar. Bitte `/payout` erneut ausführen.",
                        ephemeral=True,
                    )
                    return
                self.page = int(match[1]) - 1
                self._restore_page = False
            await self.cog.show_page(interaction, self.page + step, view=self)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if authorized(interaction):
            return True
        await interaction.response.send_message(
            "❌ Dafür fehlen dir die erforderlichen Berechtigungen.", ephemeral=True
        )
        return False

    @discord.ui.button(
        label="Zurück", style=discord.ButtonStyle.secondary, custom_id="kuhmuh:payout:previous"
    )
    async def previous(self, interaction: discord.Interaction, _button: discord.ui.Button) -> None:
        await self.change_page(interaction, -1)

    @discord.ui.button(
        label="Weiter", style=discord.ButtonStyle.secondary, custom_id="kuhmuh:payout:next"
    )
    async def next(self, interaction: discord.Interaction, _button: discord.ui.Button) -> None:
        await self.change_page(interaction, 1)


class PayoutCog(commands.Cog):
    """Gespeicherte Payout-Stufen und Aktivitätsübersicht."""

    def __init__(self, bot) -> None:
        self.bot = bot
        self.config = Config.get_conf(self, identifier=0x4B55484D50415931, force_registration=True)
        self.config.register_guild(levels={}, panel_message={})
        self._panel_lock = asyncio.Lock()
        self._view: PayoutView | None = None

    async def cog_load(self) -> None:
        panel = await self.config.guild_from_id(GUILD_ID).panel_message()
        message_id = panel.get("message_id")
        if message_id:
            self._view = PayoutView(self, 0, PAGE_SIZE + 1, restore_page=True)
            self.bot.add_view(self._view, message_id=message_id)

    async def cog_unload(self) -> None:
        async with self._panel_lock:
            if self._view is not None:
                self._view.stop()
                self._view = None

    async def _old_panel_message(self, guild: discord.Guild) -> discord.Message | None:
        panel = await self.config.guild(guild).panel_message()
        channel_id = panel.get("channel_id")
        message_id = panel.get("message_id")
        if not channel_id and not message_id:
            return None
        if not channel_id or not message_id:
            raise ValueError("Die gespeicherte Übersicht enthält unvollständige Nachrichtenangaben.")
        channel = guild.get_channel_or_thread(channel_id)
        try:
            if channel is None:
                channel = await self.bot.fetch_channel(channel_id)
            if not isinstance(channel, discord.abc.Messageable) or getattr(channel, "guild", None) != guild:
                raise ValueError("Der gespeicherte Übersichtskanal ist auf diesem Server nicht verfügbar.")
            message = await channel.fetch_message(message_id)
        except discord.NotFound:
            return None
        if self.bot.user is None or message.author.id != self.bot.user.id:
            raise ValueError("Die gespeicherte Übersicht stammt nicht von diesem Bot.")
        return message

    async def _replace_panel(
        self, interaction: discord.Interaction, embed: discord.Embed, view: PayoutView
    ) -> None:
        guild = interaction.guild
        channel_id = interaction.channel_id
        if guild is None or channel_id is None:
            await interaction.edit_original_response(content="❌ Server oder Kanal nicht verfügbar.")
            return
        try:
            old_message = await self._old_panel_message(guild)
        except (discord.HTTPException, ValueError) as exc:
            await interaction.edit_original_response(
                content=f"❌ Die alte Übersicht konnte nicht geprüft werden: {exc}"
            )
            return
        new_message = await interaction.edit_original_response(
            content=None,
            embed=embed,
            view=view,
            allowed_mentions=discord.AllowedMentions.none(),
        )
        if old_message is not None:
            try:
                await old_message.delete()
            except discord.NotFound:
                pass
            except discord.HTTPException as exc:
                try:
                    await new_message.delete()
                except discord.HTTPException as rollback_error:
                    await interaction.followup.send(
                        f"❌ Alte und neue Übersicht konnten nicht entfernt werden: {exc}; "
                        f"{rollback_error}. Bitte die neue Nachricht manuell löschen.",
                        ephemeral=True,
                    )
                else:
                    await interaction.followup.send(
                        f"❌ Die alte Übersicht konnte nicht entfernt werden: {exc}. "
                        "Die neue Übersicht wurde zurückgenommen.",
                        ephemeral=True,
                    )
                view.stop()
                return
        try:
            async with self.config.guild(guild).panel_message() as panel:
                panel.clear()
                panel.update({"channel_id": channel_id, "message_id": new_message.id})
        except (OSError, RuntimeError) as exc:
            try:
                await new_message.delete()
            except discord.HTTPException as rollback_error:
                detail = f"Die neue Nachricht konnte nicht entfernt werden: {rollback_error}."
            else:
                detail = "Die neue Nachricht wurde zurückgenommen."
            view.stop()
            if self._view is not None:
                self._view.stop()
                self._view = None
            await interaction.followup.send(
                f"❌ Die Übersicht konnte nicht dauerhaft gespeichert werden: {exc}. {detail}",
                ephemeral=True,
            )
            return
        if self._view is not None:
            self._view.stop()
        self._view = view

    async def red_delete_data_for_user(self, *, requester: str, user_id: int) -> None:
        async with self.config.guild_from_id(GUILD_ID).levels() as levels:
            levels.pop(str(user_id), None)

    @app_commands.guilds(discord.Object(id=GUILD_ID))
    @app_commands.command(name="payout", description="Payout-Übersicht anzeigen oder Stufe setzen.")
    @app_commands.describe(
        mitglied="Mitglied zum Ändern auswählen",
        stufe="Payout-Stufe von 1 bis 10",
    )
    async def payout_command(
        self,
        interaction: discord.Interaction,
        mitglied: discord.Member | None = None,
        stufe: app_commands.Range[int, 1, 10] | None = None,
    ) -> None:
        if not authorized(interaction):
            await interaction.response.send_message(
                "❌ Dafür fehlen dir die erforderlichen Berechtigungen.", ephemeral=True
            )
            return
        if (mitglied is None) != (stufe is None):
            await interaction.response.send_message(
                "❌ Bitte Mitglied und Stufe gemeinsam angeben.", ephemeral=True
            )
            return
        guild = interaction.guild
        if guild is None:
            await interaction.response.send_message("❌ Server nicht verfügbar.", ephemeral=True)
            return
        if mitglied is not None and stufe is not None:
            if not eligible(mitglied):
                await interaction.response.send_message(
                    "❌ Dieses Mitglied hat keine für die Payout-Liste vorgesehene Rolle.",
                    ephemeral=True,
                )
                return
            async with self.config.guild(guild).levels() as levels:
                levels[str(mitglied.id)] = stufe
            await interaction.response.send_message(
                f"✅ Payout-Stufe für {mitglied.mention} auf **{stufe}** gesetzt.",
                ephemeral=True,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return
        await self.show_page(interaction, 0)

    async def show_page(
        self, interaction: discord.Interaction, page: int, *, view: PayoutView | None = None
    ) -> None:
        if view is None:
            await interaction.response.defer(thinking=True)
            async with self._panel_lock:
                await self._show_page(interaction, page, view=None)
            return
        await self._show_page(interaction, page, view=view)

    async def _show_page(
        self, interaction: discord.Interaction, page: int, *, view: PayoutView | None
    ) -> None:
        guild = interaction.guild
        if guild is None:
            await interaction.edit_original_response(content="❌ Server nicht verfügbar.", view=None)
            return
        if not guild.chunked:
            if not self.bot.intents.members:
                await interaction.edit_original_response(
                    content="❌ Der Members-Intent ist erforderlich, um alle Mitglieder aufzulisten.",
                    view=None,
                )
                return
            try:
                await guild.chunk(cache=True)
            except (discord.DiscordException, TimeoutError) as exc:
                await interaction.edit_original_response(
                    content=f"❌ Mitglieder konnten nicht vollständig geladen werden: {exc}",
                    view=None,
                )
                return
        members = sorted(
            (member for member in guild.members if eligible(member)),
            key=sort_key,
        )
        page = min(max(page, 0), max(0, (len(members) - 1) // PAGE_SIZE))
        levels = await self.config.guild(guild).levels()
        logging_cog = self.bot.get_cog("LoggingCog")
        snapshot = await logging_cog.get_activity_snapshot(guild) if logging_cog else None
        embed = discord.Embed(title="Payout-Übersicht", color=discord.Color.gold())
        if snapshot is None:
            embed.description = "⚠️ Logging ist nicht geladen; Aktivitätszähler sind nicht verfügbar."
        else:
            started_at = dt.datetime.fromisoformat(snapshot["started_at"]) if snapshot["started_at"] else None
            start = discord.utils.format_dt(snapshot["start"], "f")
            end = discord.utils.format_dt(snapshot["end"], "f")
            previous_start = discord.utils.format_dt(snapshot["previous_start"], "f")
            embed.description = (
                f"Aktuell: {start} bis {end}\n"
                f"Vorher: {previous_start} bis {start}\n"
                "Zykluswechsel jeweils um 23:59 Uhr Europe/Berlin."
            )
            if started_at:
                embed.description += f"\nErfassung seit {discord.utils.format_dt(started_at, 'f')}."
            backfill = snapshot.get("backfill")
            if backfill and dt.datetime.fromisoformat(backfill["start"]) in (
                snapshot["start"], snapshot["previous_start"]
            ):
                until = discord.utils.format_dt(dt.datetime.fromisoformat(backfill["until"]), "f")
                embed.description += (
                    f"\nReaktionen und Voice vor {until} aus Logs ergänzt "
                    "(heutige Mitglieder); Nachrichten nicht nacherfasst."
                )
            else:
                embed.description += "\n⚠️ Vorherige Zeiten wurden nicht nacherfasst."
            embed.description += "\n⚠️ Fehlende Logs und Ausfälle können zu Lücken führen."
        lines = []
        for member in members[page * PAGE_SIZE : (page + 1) * PAGE_SIZE]:
            line = f"{member.mention} · **Stufe {levels.get(str(member.id), 1)}**"
            if snapshot is None:
                line += "\nAktivitätszähler nicht verfügbar."
            else:
                current = snapshot["current"].get(str(member.id), {})
                previous = snapshot["previous"].get(str(member.id), {})
                line += f"\nAktuell: {_counter_line(current)}\n-# Vorher: {_counter_line(previous)}"
            lines.append(line)
        if lines:
            embed.description = (embed.description or "") + "\n\n" + "\n\n".join(lines)
        if not members:
            embed.description = (embed.description or "") + "\nKeine passenden Mitglieder gefunden."
        embed.set_footer(
            text=f"Seite {page + 1}/{max(1, (len(members) + PAGE_SIZE - 1) // PAGE_SIZE)} · "
            "Ändern mit /payout Mitglied und Stufe"
        )
        if view is None:
            view = PayoutView(self, page, len(members))
            await self._replace_panel(interaction, embed, view)
            return
        previous_page = view.page
        view.set_page(page, len(members))
        try:
            await interaction.edit_original_response(
                content=None,
                embed=embed,
                view=view,
                allowed_mentions=discord.AllowedMentions.none(),
            )
        except (discord.HTTPException, TimeoutError):
            view.set_page(previous_page, len(members))
            raise
