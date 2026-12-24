import datetime as dt
import re
from collections import defaultdict
from zoneinfo import ZoneInfo

import discord

from .settings import (
    EDANIA_EMOJI,
    GYFIN_EMOJI,
    MIRUMOK_EMOJI,
    MUHKUH_EMOJI,
    OLUN_EMOJI,
    PILAFE_EMOJI,
    WEEKDAYS_DE,
)


def _format_day(d: dt.date) -> str:
    wd = WEEKDAYS_DE[d.weekday()]
    return f"{wd}, {d.day:02d}.{d.month:02d}."


def _extract_time_sort_key(start_text: str) -> tuple[int, int]:
    """
    Sortiert fixe Uhrzeiten vor "jetzt/später/nach absprache".
    Wenn keine Uhrzeit erkannt wird => (99, 99)
    """
    t = (start_text or "").strip().lower()

    # 20:30
    m = re.search(r"\b([01]?\d|2[0-3])[:.]\s*([0-5]\d)\b", t)
    if m:
        return (int(m.group(1)), int(m.group(2)))

    # 20 uhr / 20uhr / 20
    m = re.search(r"\b([01]?\d|2[0-3])\s*(uhr)?\b", t)
    if m:
        return (int(m.group(1)), 0)

    return (99, 99)


BERLIN = ZoneInfo("Europe/Berlin")

SECTIONS = {
    "normal": f"{MUHKUH_EMOJI} Muhhelfer – Normal",
    "schwer": f"{MUHKUH_EMOJI} Muhhelfer – Schwer",
    "mirumok": f"{MIRUMOK_EMOJI} Gruppenspots – Mirumok",
    "gyfin": f"{GYFIN_EMOJI} Gruppenspots – Gyfin",
    "olun": f"{OLUN_EMOJI} Gruppenspots – Olun Normal",
    "dehkia1": f"{OLUN_EMOJI} Gruppenspots – Olun Dehkia 1",
    "dehkia2": f"{OLUN_EMOJI} Gruppenspots – Olun Dehkia 2",
    "edania": f"{EDANIA_EMOJI} Gruppenspots – Edania",
    "pilafe": f"{PILAFE_EMOJI} Pila Fe",
    "atoraxxion": "🏛️ Atoraxxion",
    "altar": "🩸 Altar des Blutes",
}


def section(data: dict) -> str:
    category = data.get("category")
    if category == "muhhelfer":
        return "schwer" if data.get("difficulty") == "schwer" else "normal"
    if category != "spots":
        return str(category)
    spot = str(data.get("spot_key")).lower().strip()
    if spot == "olun":
        tier = str(data.get("olun_tier")).lower().replace("_", "").strip()
        for level in ("1", "2"):
            if tier in (level, "d" + level, "dehkia" + level):
                return "dehkia" + level
    return spot


def run_count(data: dict) -> int:
    runs = data.get("atoraxxion_runs") or data.get("atoraxxion_run") or []
    if isinstance(runs, str):
        runs = [runs]
    keys = {str(run).strip().lower() for run in runs}
    if keys.intersection({"full", "complete_run", "komplett", "complete", "all"}):
        return 4
    return len(keys.intersection({"vahmalkea", "sycrakea", "yolunakea", "orzekea"}))


def status(data: dict) -> int:
    if data.get("is_closed"):
        return 2
    return int(len(data.get("participants") or []) >= int(data.get("max_players") or 2))


def format_entry(data: dict) -> str:
    state = ("🟢 **Offen", "🔴 **Voll", "🔴 **Geschlossen")[status(data)]
    count = len(data.get("participants") or [])
    maximum = int(data.get("max_players") or 2)
    parts = []
    if data.get("category") == "quick":
        label = discord.utils.escape_markdown(str(data.get("template_label") or "Gruppensuche"))
        title = discord.utils.escape_markdown(str(data.get("title") or "—"))
        parts.append(f"{label} – {title}")
    for field, label in (("start_text", ""), ("duration_text", ""), ("req_text", "Req: ")):
        value = str(data.get(field) or "").strip()
        if value and value != "—":
            parts.append(label + value)
    if data.get("category") == "pilafe" and data.get("scroll_amount"):
        parts.append(f"Menge: {data['scroll_amount']}")
    if data.get("category") == "atoraxxion" and (n := run_count(data)):
        parts.append(f"🏛️ Run: {'Kompletter Run' if n == 4 else 'Teil-Run'} ({n}/4)")
    details = " — " + " | ".join(parts) if parts else ""
    jump = (
        f"https://discord.com/channels/{data['guild_id']}/{data['channel_id']}/{data['message_id']}"
    )
    return f"{state} | {count}/{maximum}**{details} ➜ #{data.get('channel_name') or '—'} {jump}"


def render_dashboard(which: str, items: list[dict], today: dt.date) -> discord.Embed:
    groups = defaultdict(list)
    quick = []
    for data in items:
        if data.get("category") == "quick":
            if not data.get("is_closed"):
                quick.append(data)
        else:
            groups[data["day_date_iso"], section(data)].append(data)
    lines = [
        "ℹ️ **Info**",
        "• 🟢 Offen  • 🔴 Voll/Geschlossen",
        "• „➜ #channel …“ ist der Jump-Link zum Post",
        "• Termine für die nächsten **7 Tage**",
        "",
    ]
    if quick:
        lines.append(f"### Gruppen ohne Termin ({len(quick)})")
        # Auch bei vielen freien Suchen Platz für die Wochenübersicht lassen.
        remaining = 1800
        for index, entry in enumerate(sorted(quick, key=status)):
            line = format_entry(entry)
            remaining -= len(line) + 1
            if remaining < 0:
                lines.append(f"… {len(quick) - index} weitere Gruppen ohne Termin")
                break
            lines.append(line)
        lines.append("")
    for offset in range(7):
        day = today + dt.timedelta(days=offset)
        lines.append(f"### {_format_day(day)}")
        empty = True
        for key, title in SECTIONS.items():
            entries = groups.get((day.isoformat(), key))
            if not entries:
                continue
            empty = False
            entries.sort(
                key=lambda d: (status(d), _extract_time_sort_key(str(d.get("start_text") or "")))
            )
            lines.append(f"__{title} ({len(entries)})__")
            lines.extend(format_entry(entry) for entry in entries)
        if empty:
            lines.extend(["_Keine Gruppensuchen_", ""])
    result = ""
    for line in lines:
        if len(result) + len(line) > 4070:
            result += "… (gekürzt)"
            break
        result += line + "\n"
    embed = discord.Embed(title=f"Gruppenübersicht - {which.upper()}", description=result.rstrip())
    latest = max((int(d.get("updated_at") or 0) for d in items), default=0)
    stamp = (
        dt.datetime.fromtimestamp(latest, BERLIN).strftime("%d.%m.%Y %H:%M Uhr") if latest else "—"
    )
    embed.set_footer(text=f"Aktualisiert: {stamp}")
    return embed
