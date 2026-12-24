from .settings import (
    ELEVATED_MEMBER_ROLE_IDS,
    HERDENGENOSSE_ROLE_ID,
    MEMBER_ROLE_ID,
    STALLBESUCHER_ROLE_ID,
    WELCOME_ANTI_SPAM_ENABLED,
)

DEFAULT_GUILD = {
    "welcome_users": {},
    "last_welcome_media_url": None,
    "last_welcome_text": None,
    "last_welcome_title": None,
}


def note_friend(record: dict, *, initial: bool = False) -> None:
    history = record.setdefault("member_history", {})
    count = int(history.get("friend_status_count", 0))
    history["friend_status_count"] = max(1, count) if initial else count + 1
    history["was_former_member"] = True
    record["previous_status"] = "friend"


def welcome_type(record: dict, roles: set[int]) -> str | None:
    history = record.get("member_history", {})
    count = history.get("friend_status_count", 0)
    returning = (
        HERDENGENOSSE_ROLE_ID in roles
        or record.get("previous_status") in {"friend", "former_member"}
        or history.get("was_former_member")
        or count > 0
    )
    already_returned = (
        record.get("last_welcome_type") == "welcome_back"
        and history.get("last_welcomed_friend_count") == count
    )
    known = record.get("welcome_count", 0) > 0 or record.get("member_initialized", False)
    if WELCOME_ANTI_SPAM_ENABLED and known and (not returning or already_returned):
        return None
    return "welcome_back" if returning else "welcome"


def mark_sent(record: dict, roles: set[int], kind: str, now: str) -> None:
    record.setdefault("first_welcome_at", now)
    record["last_welcome_at"] = now
    record["welcome_count"] = int(record.get("welcome_count", 0)) + 1
    record["previous_status"] = (
        "friend"
        if HERDENGENOSSE_ROLE_ID in roles
        else ("entry" if STALLBESUCHER_ROLE_ID in roles else "unknown")
    )
    record["last_welcome_type"] = kind
    history = record.setdefault("member_history", {})
    history["was_member"] = True
    history["was_former_member"] = HERDENGENOSSE_ROLE_ID in roles
    if kind == "welcome_back":
        history["last_welcomed_friend_count"] = history.get("friend_status_count", 0)


def initialize(users: dict, members, now: str) -> dict[str, int]:
    counts = {"member": 0, "elevated": 0, "friend": 0}
    for member in members:
        roles = {role.id for role in member.roles}
        regular = MEMBER_ROLE_ID in roles
        elevated = bool(roles & ELEVATED_MEMBER_ROLE_IDS)
        friend = HERDENGENOSSE_ROLE_ID in roles
        if not (regular or elevated or friend):
            continue
        record = users.setdefault(str(member.id), {})
        record.update(user_id=member.id, initial_roles_flagged_at=now)
        if regular or elevated:
            record["member_initialized"] = True
            counts["member"] += int(regular)
            counts["elevated"] += int(elevated)
        if friend:
            note_friend(record, initial=True)
            counts["friend"] += 1
    return counts
