from __future__ import annotations

from .settings import (
    AKVK_NORMAL,
    AKVK_SCHWER,
    OLUN_REQ,
    SPOT_REQ,
)


def _allowed_party_range(category: str) -> tuple[int, int]:
    return 2, 3 if category in ("spots", "altar") else 5


def _default_req_for(data: dict) -> str:
    cat = data.get("category")
    if cat == "muhhelfer":
        diff = data.get("difficulty", "normal")
        return AKVK_SCHWER if diff == "schwer" else AKVK_NORMAL

    if cat == "spots":
        spot = data.get("spot_key", "")
        if spot == "olun":
            tier = str(data.get("olun_tier") or "normal").lower()
            return OLUN_REQ.get(tier, "")
        return SPOT_REQ.get(spot, "")

    return ""
