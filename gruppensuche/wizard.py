from __future__ import annotations

from typing import TYPE_CHECKING

import discord

from .categories import _default_req_for
from .core.access import _is_admin_only
from .games.bdo.helpers import _sum_runs
from .games.bdo.settings import ACTIVE_SPOTS, ENABLED_CATEGORIES
from .modals import DetailsModal, open_modal
from .session import Step, WizardSession
from .wizard_bosses import BossSelectView, DifficultyView, DoubleRunView
from .wizard_dungeons import AltarStepView, AtoraxxionRunView
from .wizard_party import PartySizeView
from .wizard_spots import OlunTierView, SpotSelectView
from .wizard_start import DaySelectView, StartView

if TYPE_CHECKING:
    from .base import SearchCog


class Wizard:
    def __init__(self, cog: SearchCog):
        self.cog = cog

    def remember_wizard_interaction(
        self, session: WizardSession, interaction: discord.Interaction
    ) -> None:
        msg = getattr(interaction, "message", None)

        if msg is not None and getattr(msg.flags, "ephemeral", False):
            session.wizard_interaction = interaction
            return

        if session.wizard_interaction is None:
            session.wizard_interaction = interaction

    async def send_step(self, interaction: discord.Interaction, session: WizardSession, step: str):
        session.current_step = step
        self.remember_wizard_interaction(session, interaction)
        renderers = {
            Step.START: self.send_start,
            Step.DIFFICULTY: self.send_difficulty,
            Step.BOSSES: self.send_boss_select,
            Step.DOUBLE: self.send_double_run,
            Step.SPOT: self.send_spot_select,
            Step.DAY: self.send_day_selection,
            Step.PARTY: self.send_party_size,
            Step.ALTAR_STEP: self.send_altar_steps,
            Step.DETAILS: self.send_final_form,
            Step.OLUN_TIER: self.send_olun_tier,
            Step.EDIT_MENU: self.cog.edits.send_edit_menu,
            Step.ATORAXXION_RUNS: self.send_atoraxxion_runs,
        }
        render = renderers.get(step)
        if render is None:
            await self.cog._ephemeral_notice(interaction, "❌ Unbekannter Schritt.")
            return
        await render(interaction, session)

    def resolve_back_target_for_day(self, session: WizardSession) -> str:
        """
        Wenn wir DAY anzeigen: Wohin zeigt der Zurück-Button?
        Das hängt von Kategorie / Flow ab.
        """
        if session.mode == "edit":
            return Step.EDIT_MENU

        cat = (session.category or "").lower()

        if cat == "atoraxxion":
            return Step.ATORAXXION_RUNS

        if cat == "altar":
            return Step.START

        if cat == "spots":
            if (session.spot_key or "") == "olun":
                return Step.OLUN_TIER
            return Step.SPOT

        if cat == "pilafe":
            return Step.START

        total = _sum_runs(session.boss_runs)
        prev = Step.BOSSES if total >= 5 else Step.DOUBLE
        return prev

    def resolve_next_step(self, session: WizardSession, current_step: str) -> str:
        """
        Zentrale Next-Entscheidung.
        Gibt den nächsten Step zurück.
        """
        cat = session.category or ""

        if not ENABLED_CATEGORIES.get(cat):
            session.category = None
            return Step.START
        if cat == "spots" and session.spot_key and session.spot_key not in ACTIVE_SPOTS:
            session.spot_key = None
            return Step.SPOT

        if current_step == Step.START:
            return {
                "muhhelfer": Step.DIFFICULTY,
                "spots": Step.SPOT,
                "atoraxxion": Step.ATORAXXION_RUNS,
                "pilafe": Step.DAY,
                "altar": Step.DAY,
            }.get(cat, Step.START)
        if current_step == Step.DIFFICULTY:
            return Step.BOSSES
        if current_step == Step.BOSSES:
            return Step.DAY if _sum_runs(session.boss_runs) >= 5 else Step.DOUBLE
        if current_step == Step.SPOT and session.spot_key == "olun":
            return Step.OLUN_TIER
        if current_step in (Step.DOUBLE, Step.ATORAXXION_RUNS):
            return Step.EDIT_MENU if session.mode == "edit" else Step.DAY
        if current_step in (Step.SPOT, Step.OLUN_TIER):
            return Step.DAY
        if current_step == Step.DAY:
            return Step.PARTY
        if current_step == Step.PARTY and cat == "altar":
            return Step.ALTAR_STEP
        if current_step in (Step.PARTY, Step.ALTAR_STEP):
            return Step.EDIT_MENU if session.mode == "edit" else Step.DETAILS
        return Step.START

    async def goto_next(
        self, interaction: discord.Interaction, session: WizardSession, current_step: str
    ):
        next_step = self.resolve_next_step(session, current_step)
        await self.send_step(interaction, session, next_step)

    async def send_start(self, interaction: discord.Interaction, session: WizardSession):
        view = StartView(self.cog, session)
        await self.cog._edit_or_send_ephemeral(interaction, view.embed(), view)

    async def send_day_selection(self, interaction: discord.Interaction, session: WizardSession):
        view = DaySelectView(self.cog, session)
        await self.cog._edit_or_send_ephemeral(interaction, view.embed(), view)

    async def send_difficulty(self, interaction: discord.Interaction, session: WizardSession):
        view = DifficultyView(self.cog, session)
        await self.cog._edit_or_send_ephemeral(interaction, view.embed(), view)

    async def send_boss_select(self, interaction: discord.Interaction, session: WizardSession):
        view = BossSelectView(self.cog, session)
        await self.cog._edit_or_send_ephemeral(interaction, view.embed(), view)

    async def send_double_run(self, interaction: discord.Interaction, session: WizardSession):
        view = DoubleRunView(self.cog, session)
        await self.cog._edit_or_send_ephemeral(interaction, view.embed(), view)

    async def send_spot_select(self, interaction: discord.Interaction, session: WizardSession):
        if len(ACTIVE_SPOTS) == 1 and session.mode == "create":
            session.spot_key = ACTIVE_SPOTS[0]
            await self.goto_next(interaction, session, Step.SPOT)
            return

        view = SpotSelectView(self.cog, session)
        await self.cog._edit_or_send_ephemeral(interaction, view.embed(), view)

    async def send_party_size(self, interaction: discord.Interaction, session: WizardSession):
        member = interaction.user if isinstance(interaction.user, discord.Member) else None
        allow_one = bool(member and _is_admin_only(member))

        view = PartySizeView(self.cog, session, current=session.max_players, allow_one=allow_one)
        await self.cog._edit_or_send_ephemeral(interaction, view.embed(), view)

    async def send_altar_steps(self, interaction: discord.Interaction, session: WizardSession):
        view = AltarStepView(self.cog, session)
        await self.cog._edit_or_send_ephemeral(interaction, view.embed(), view)

    async def send_atoraxxion_runs(
        self,
        interaction: discord.Interaction,
        session: WizardSession,
        back_target: str = Step.START,
    ):
        view = AtoraxxionRunView(self.cog, session, back_target=back_target)
        await self.cog._edit_or_send_ephemeral(interaction, view.embed(), view)

    async def send_final_form(self, interaction: discord.Interaction, session: WizardSession):
        defaults = {
            "own_ap": session.own_ap,
            "duration_text": session.duration_text,
            "start_text": session.start_text,
            "req_text": session.req_text,
            "notes": session.notes,
            "scroll_amount": session.scroll_amount,
            "req_default": _default_req_for(
                {
                    "category": session.category,
                    "difficulty": session.difficulty,
                    "spot_key": session.spot_key,
                    "olun_tier": session.olun_tier,
                }
            ),
        }

        await open_modal(interaction, DetailsModal(self.cog, session, defaults=defaults))

    async def send_olun_tier(self, interaction: discord.Interaction, session: WizardSession):
        view = OlunTierView(self.cog, session)
        await self.cog._edit_or_send_ephemeral(interaction, view.embed(), view)
