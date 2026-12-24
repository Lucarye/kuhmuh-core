from __future__ import annotations

import discord

from .helpers import _fmt_thousands_de


def _fmt_altar_stage(stage_val: object) -> str:
    try:
        n = int(str(stage_val))
        if n < 1:
            return "—"
        return f"Stage {n}"
    except (TypeError, ValueError):
        return "—"


def _fmt_player_with_ap_stage_and_egg(
    mention: str,
    ap_val: str | None,
    stage_val: object,
    egg_text: str | None,
) -> str:
    ap_disp = _fmt_thousands_de(ap_val) if ap_val else None
    stage_disp = _fmt_altar_stage(stage_val)

    parts = [mention]
    if ap_disp:
        parts.append(f"({ap_disp} AP)")
    if stage_disp != "—":
        parts.append(f"({stage_disp})")

    base = " ".join(parts)
    if egg_text:
        return f"{base} ✨ {egg_text}"
    return base


def _fmt_duration_minutes(total_minutes: int) -> str:
    total_minutes = max(0, total_minutes)
    hours, minutes = divmod(total_minutes, 60)
    if hours > 0:
        return f"~{hours}h {minutes:02d}m"
    return f"~{minutes}m"


ALTAR_REQUIRED_STATS_BY_STEP = {
    1: {"division": "general", "ap": 300, "dp": 390},
    2: {"division": "general", "ap": 305, "dp": 390},
    3: {"division": "head", "ap": 310, "dp": 400},
    4: {"division": "general", "ap": 315, "dp": 400},
    5: {"division": "general", "ap": 320, "dp": 400},
    6: {"division": "head", "ap": 325, "dp": 410},
    7: {"division": "general", "ap": 330, "dp": 410},
    8: {"division": "general", "ap": 335, "dp": 420},
    9: {"division": "head", "ap": 340, "dp": 430},
    10: {"division": "general", "ap": 345, "dp": 430},
    11: {"division": "general", "ap": 350, "dp": 430},
    12: {"division": "head", "ap": 355, "dp": 430},
    13: {"division": "general", "ap": 360, "dp": 430},
    14: {"division": "general", "ap": 365, "dp": 440},
    15: {"division": "head", "ap": 370, "dp": 440},
    16: {"division": "general", "ap": 375, "dp": 440},
    17: {"division": "general", "ap": 380, "dp": 440},
    18: {"division": "head", "ap": 385, "dp": 450},
    19: {"division": "general", "ap": 390, "dp": 450},
    20: {"division": "general", "ap": 395, "dp": 450},
    21: {"division": "head", "ap": 400, "dp": 460},
    22: {"division": "general", "ap": 405, "dp": 465},
    23: {"division": "general", "ap": 410, "dp": 470},
    24: {"division": "head", "ap": 415, "dp": 475},
}


ALTAR_BOSS_BY_STEP = {
    3: "Kutum",
    6: "Ronin",
    9: "Sangoon",
    12: "Duoksini",
    15: "Gumiho",
    18: "Jigwi",
    21: "Jordine",
    24: "Enslar",
}


def _altar_required_stats_for_step(step: object | None) -> dict | None:
    try:
        step_n = int(str(step)) if step is not None else None
    except (TypeError, ValueError):
        return None
    if step_n is None:
        return None
    stats = ALTAR_REQUIRED_STATS_BY_STEP.get(step_n)
    return dict(stats) if isinstance(stats, dict) else None


def _altar_recommended_ap_lines(
    *, start_step: object | None = None, target_step: object | None = None
) -> list[str]:
    try:
        start_n = int(str(start_step)) if start_step is not None else None
    except (TypeError, ValueError):
        start_n = None

    try:
        target_n = int(str(target_step)) if target_step is not None else None
    except (TypeError, ValueError):
        target_n = None

    lines: list[str] = []
    for step, stats in ALTAR_REQUIRED_STATS_BY_STEP.items():
        ap = stats.get("ap")
        dp = stats.get("dp")
        marks: list[str] = []
        if start_n == step:
            marks.append("Dein Stand")
        if target_n == step:
            marks.append("Ziel")

        suffix = f" ({', '.join(marks)})" if marks else ""
        boss = ALTAR_BOSS_BY_STEP.get(step)
        boss_text = f" – {boss}" if boss else ""
        line = f"• Stufe {step}: {ap} AP / {dp} VK{boss_text}{suffix}"
        if marks:
            line = f"**{line}**"
        lines.append(line)

    return lines


def _altar_recommended_ap_columns(
    *, start_step: object | None = None, target_step: object | None = None
) -> tuple[str, str]:
    lines = _altar_recommended_ap_lines(start_step=start_step, target_step=target_step)
    left = "\n".join(lines[:12]) if lines[:12] else "—"
    right = "\n".join(lines[12:]) if lines[12:] else "—"
    return left, right


def _build_altar_values_embed(
    *,
    start_step: object | None = None,
    target_step: object | None = None,
    title: str = "🩸 Gruppensuche – Altar des Blutes",
    description: str | None = None,
) -> discord.Embed:
    recommended_left, recommended_right = _altar_recommended_ap_columns(
        start_step=start_step,
        target_step=target_step,
    )

    embed = discord.Embed(
        title=title,
        description=description,
    )
    embed.add_field(
        name="Stage 1-12",
        value=recommended_left,
        inline=True,
    )
    embed.add_field(
        name="Stage 13-24",
        value=recommended_right,
        inline=True,
    )
    return embed


def _altar_selected_ap_lines(
    *, start_step: object | None = None, target_step: object | None = None
) -> list[str]:
    lines: list[str] = []

    try:
        start_n = int(str(start_step)) if start_step is not None else None
    except (TypeError, ValueError):
        start_n = None

    try:
        target_n = int(str(target_step)) if target_step is not None else None
    except (TypeError, ValueError):
        target_n = None

    if start_n is not None:
        start_stats = _altar_required_stats_for_step(start_n)
        if start_stats is not None:
            boss = ALTAR_BOSS_BY_STEP.get(start_n)
            boss_text = f" – {boss}" if boss else ""
            lines.append(
                f"• Start-Stufe {start_n}: {start_stats['ap']} AP / {start_stats['dp']} VK{boss_text}"
            )

    if target_n is not None:
        target_stats = _altar_required_stats_for_step(target_n)
        if target_stats is not None:
            boss = ALTAR_BOSS_BY_STEP.get(target_n)
            boss_text = f" – {boss}" if boss else ""
            lines.append(
                f"• Ziel-Stufe {target_n}: {target_stats['ap']} AP / {target_stats['dp']} VK{boss_text}"
            )

    return lines


def _altar_ap_warning_for_target(target_step: object, ap_val: object) -> str | None:
    try:
        step = int(str(target_step))
        ap = int(str(ap_val).replace(".", "").replace(" ", "").replace(",", ""))
    except (TypeError, ValueError):
        return None

    required_stats = _altar_required_stats_for_step(step)
    if required_stats is None:
        return None
    required = required_stats["ap"]

    diff = required - ap
    if diff > 20:
        return (
            f"⚠️ Deine AP liegt **{diff}** unter der empfohlenen AP für "
            f"**Stufe {step}** ({required_stats['ap']} AP / {required_stats['dp']} VK)."
        )
    return None


def _altar_current_start_stage(data: dict) -> int | None:
    participants = [int(x) for x in (data.get("participants") or [])]

    participant_stage = data.get("participant_altar_stage")
    if not isinstance(participant_stage, dict):
        participant_stage = {}

    stages: list[int] = []
    for uid in participants:
        raw = participant_stage.get(str(uid))
        try:
            n = int(str(raw))
            if n >= 1:
                stages.append(n)
        except (TypeError, ValueError):
            continue

    if not stages:
        return None

    return min(stages)


def _altar_estimated_duration_minutes(data: dict) -> int | None:
    start_stage = _altar_current_start_stage(data)

    try:
        target_stage = int(str(data.get("altar_target_step")))
    except (TypeError, ValueError):
        return None

    if target_stage < 1:
        return None

    if start_stage is None:
        return None

    if target_stage < start_stage:
        return None

    if target_stage == start_stage:
        return 8

    return (target_stage - start_stage) * 8
