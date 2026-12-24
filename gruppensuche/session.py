from __future__ import annotations

from dataclasses import dataclass, field

import discord


class Step:
    START = "start"
    DIFFICULTY = "difficulty"
    BOSSES = "bosses"
    DOUBLE = "double"
    SPOT = "spot"
    DAY = "day"
    PARTY = "party"
    DETAILS = "details"
    EDIT_MENU = "edit_menu"
    OLUN_TIER = "olun_tier"
    ATORAXXION_RUNS = "atoraxxion_runs"
    ALTAR_STEP = "altar_step"


@dataclass
class WizardSession:
    user_id: int
    guild_id: int
    mode: str = "create"  # "create" | "edit"
    edit_message_id: int | None = None
    wizard_interaction: discord.Interaction | None = None
    submitted: bool = False
    current_step: str | None = None

    category: str | None = None
    day_date_iso: str | None = None

    difficulty: str | None = None  # muhhelfer: "normal"|"schwer"
    boss_runs: dict[str, int] = field(default_factory=dict)

    spot_key: str | None = None
    olun_tier: str | None = None  # spots/olun: "normal"|"dehkia1"|"dehkia2"

    max_players: int | None = None

    scroll_amount: str | None = None  # pilafe required on create
    duration_text: str | None = None
    start_text: str | None = None
    req_text: str | None = None
    notes: str | None = None
    own_ap: str | None = None

    atoraxxion_runs: list[str] = field(default_factory=list)

    altar_cleared_step: int | None = None
    altar_target_step: int | None = None
