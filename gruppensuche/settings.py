from __future__ import annotations

TEST_CHANNEL_ID = 1199322485297000528
TEST_ROLE_ID = 1445018518562017373
LOG_CHANNEL_ID: int = 1460298038269575282
DEV_ALERT_ROLE_ID: int = 1445018518562017373
ROLE_NORMAL_ID = 1424769286790054050
ROLE_SCHWER_ID = 1577691819238629537
ROLE_OLUN_NORMAL_ID = 1471825236357025802
ROLE_OLUN_DEHKIA1_ID = 1471825732798779422
ROLE_OLUN_DEHKIA2_ID = 1471825918480875626
ROLE_MIRUMOK_ID = 1459832247405248707
ROLE_GYFIN_ID = 1459832490603708590
ROLE_EDANIA_ID = 1483214699754688562
ROLE_PILAFE_ID = 1458832343149318269
ROLE_ALTAR_ID = 1459833455369130140
ROLE_ATORAXXION_ID = 1463872163516911808
ADMIN_ROLE_ID: int | None = 1452050940952838214
OFFIZIER_ROLE_ID: int | None = 1198652039312453723
PING_COOLDOWN_SECONDS = 600
PARTICIPANT_PING_COOLDOWN_SECONDS = 60
WIZARD_TIMEOUT_SECONDS = 300  # 5 Minuten (oder 600 = 10 Minuten)
MUHKUH_EMOJI = "<:muhkuh:1207038544510586890>"
PILAFE_EMOJI = "<:pilafe:1450051653297504368>"
MIRUMOK_EMOJI = "<:Mirumok:1461101498954940428>"
GYFIN_EMOJI = "<:Gyfin:1461102103266066502>"
CHEER_EMOJI = "<:blackspiritcheer:1199730129476268183>"
OLUN_EMOJI = "<:olun:1471826612394655857>"
EDANIA_EMOJI = "<:edania:1483216698625753088>"
EASTER_EGG_AP = 432
EASTER_EGG_MARK = " ✨"
EASTER_EGG_TEXT_POOL = [
    "hat wohl heimlich +AP im Stall gefunden",
    f"ist offiziell overcapped {MUHKUH_EMOJI}",
    "bringt Kuhkraft auf Maximum",
    "hat den Black Spirit überredet",
    "AP ist nicht alles… außer heute 😄",
    "rein statistisch beeindruckend",
    "overcap confirmed.",
    "die Herde beobachtet dich.",
    "vom Schwarzgeist gesegnet",
    "hat wohl einem GM geholfen 😉",
    "trägt die Hörner der Macht",
    "Softcap? Kenn ich nicht.",
    "lebt jenseits von Sheet-AP",
    "hat das Gras cap-optimiert",
    "ist offiziell im Endgame-Endgame",
    "steht jetzt im Heu-Archiv",
    "intern bekannt.",
    "wir prüfen das nochmal… vielleicht.",
    "offiziell nicht kommentiert.",
    "hat die Kuhmuh-Schwelle überschritten",
    "ist vermutlich noch im Tutorial.",
    "rein hypothetisch vollkommen angemessen.",
    "statistisch fragwürdig. Praktisch beeindruckend.",
    f"Heu-Level: Endstufe {MUHKUH_EMOJI}",
    "im internen Gras-Register vermerkt",
    "der Schwarzgeist schaut irritiert 👀",
    "RNG hat weggesehen 🎲",
    "Cronsteine wurden geopfert",
    "über dem empfohlenen Patchlevel",
    "Sheet-AP ist nur ein Vorschlag",
    "ist wohl die Katze über die Tastatur gelaufen..",
    "Legenden beginnen genau so.",
]
NEGATIVE_EASTER_EGG_TEXT_POOL = [
    "macht heute einen AP-Rückwärtssalto",
    "Minus ist auch eine Richtung",
    "der Schwarzgeist zählt rückwärts",
    "AP macht gerade Winterschlaf",
    "grast souverän unter null",
    "Mathematik sagt: interessant",
    "betreibt kreatives Rechnen",
    "der Build lädt noch",
    "unter null, aber entspannt",
    "das ist taktisches Minus",
    "AP nimmt die Abkürzung nach unten",
    "die Herde bleibt ganz gelassen",
    "heute mit eingebautem Tiefgang",
    "der Schwarzgeist plant neu",
    "unter null beginnt der Spaß",
    "AP auf Entdeckungstour",
    "das Glas ist trotzdem halb voll",
    "kurz die Schwerkraft testen",
    "negativ geladen, positiv drauf",
    "AP macht einen kleinen Umweg",
    "heute ist unten oben",
    "der Wert bleibt entspannt",
    "Minus mit Stil",
    "die Zahlen tanzen rückwärts",
    "AP hat Gegenwind",
    "locker durch den Nullpunkt",
    "der Rechenweg ist kreativ",
    "Tiefgang erfolgreich aktiviert",
]
GUILD_ID = 1198649628787212458
AKVK_NORMAL = "330 / 401"
AKVK_SCHWER = "395 / 450"
BOSSES: list[tuple[str, str]] = [
    ("bulgasal", "Bulgasal"),
    ("jigwi", "Jigwi"),
    ("uturi", "Uturi"),
    ("dunkler_bonghwang", "Dunkler Bonghwang"),
    ("bihyung", "Bihyung"),
    ("entthronter_kronprinz", "Entthronter Kronprinz"),
    ("knabe_blau", "Knabe in Blau"),
]
SPOTS: list[tuple[str, str]] = [
    ("mirumok", "Mirumok"),
    ("gyfin", "Gyfin"),
    ("olun", "Olun"),
    ("edania", "Edania"),
]
SPOT_REQ: dict[str, str] = {
    "mirumok": "350 / 427",
    "gyfin": "370 / 440",
    "olun": "",  # bleibt leer, weil tier-basiert (siehe OLUN_REQ)
    "edania": "385 / 450",
}
OLUN_REQ: dict[str, str] = {
    "normal": "290 / 380",
    "dehkia1": "325 / 400",
    "dehkia2": "340 / 430",
}
SPOT_TOTAL_AP: dict[str, str] = {
    "mirumok": "Total AP 1565 - 1595",
    "gyfin": "Total AP 1650 - 1680",
    "olun": "",  # bleibt leer, weil tier-basiert (siehe OLUN_TOTAL_AP)
    "edania": "Total AP 1850 - 1880",
}
OLUN_TOTAL_AP: dict[str, str] = {
    "normal": "Total AP 1000 - 1030",
    "dehkia1": "Total AP 1320 - 1350",
    "dehkia2": "Total AP 1460 - 1490",
}
ATORAXXION_DUNGEONS: list[tuple[str, str]] = [
    ("vahmalkea", "Vahmalkea"),
    ("sycrakea", "Sycrakea"),
    ("yolunakea", "Yolunakea"),
    ("orzekea", "Orzekea"),
]
SPOT_PING_ROLE: dict[str, int] = {
    "mirumok": ROLE_MIRUMOK_ID,
    "gyfin": ROLE_GYFIN_ID,
    "edania": ROLE_EDANIA_ID,
}
FEATURE_MUHHILFER = True
FEATURE_SPOTS = True
FEATURE_SPOTS_GYFIN = True
FEATURE_SPOTS_MIRUMOK = True
FEATURE_SPOTS_OLUN = True
FEATURE_SPOTS_EDANIA = True
FEATURE_PILAFE = True
FEATURE_ALTAR = True
FEATURE_ATORAXXION = True
FEATURE_POST_IN_CURRENT_CHANNEL = True
FEATURE_DM_REMINDERS = True
FEATURE_AUTO_CLOSE = True
ROLE_NO_DM_ID_LIVE = 1466752408779751509
ROLE_NO_DM_ID_TEST = 1466761625158684817

ACTIVE_SPOTS = tuple(
    key
    for key, enabled in (
        ("mirumok", FEATURE_SPOTS_MIRUMOK),
        ("gyfin", FEATURE_SPOTS_GYFIN),
        ("olun", FEATURE_SPOTS_OLUN),
        ("edania", FEATURE_SPOTS_EDANIA),
    )
    if enabled
)
ENABLED_CATEGORIES = {
    "muhhelfer": FEATURE_MUHHILFER,
    "spots": FEATURE_SPOTS and bool(ACTIVE_SPOTS),
    "pilafe": FEATURE_PILAFE,
    "altar": FEATURE_ALTAR,
    "atoraxxion": FEATURE_ATORAXXION,
}
