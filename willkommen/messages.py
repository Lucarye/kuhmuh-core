import random

import discord

from .settings import WELCOME_HOLY_COW_CHANCE, WELCOME_HOLY_COW_IMAGE_URL, WELCOME_IMAGE_URL

WELCOME_LINES = (
    "Die Herde hat Zuwachs bekommen!",
    "Ein neues Kalb ist auf der Weide angekommen.",
    "Macht Platz auf der Weide - unsere Herde wächst!",
    "Muhment mal ... da ist ja jemand Neues!",
    "Frisches Muhen auf der Weide!",
    "Die KuhMuhs freuen sich über Verstärkung.",
    "Ein neues Paar Hufe betritt die Weide.",
    "Die Stallglocke läutet für dich!",
    "Neue Hufe, neue Geschichten.",
    "Die Weide bekommt Gesellschaft.",
    "Ein herzliches Muh aus der Herde!",
    "Die Milchbar ist offen und die Herde wächst weiter.",
    "Die Herde rückt ein Stück zusammen - du bist jetzt dabei!",
    "Die KuhMuhs begrüßen ein neues Gesicht!",
    "Heute gibt es ein besonders fröhliches Muh für dich.",
    "Die Herde hat Verstärkung auf vier Hufen bekommen.",
    "Ein neuer Tag, ein neues Herdenmitglied.",
    "Die Weide wird bunter - herzlich willkommen!",
    "Die Herde zählt jetzt ein Mitglied mehr.",
    "Das nächste Abenteuer auf der Weide kann beginnen.",
    "Die KuhMuh-Gemeinschaft freut sich auf dich.",
    "Ein frischer Wind weht durch den Stall.",
    "Willkommen an dem Ort, an dem jedes Muh dazugehört.",
)

WELCOME_BACK_LINES = (
    "Da kennt jemand den Weg zur Weide noch!",
    "Eine bekannte Kuh ist wieder da.",
    "Die Herde bekommt ein bekanntes Gesicht zurück.",
    "Zurück auf der Weide!",
    "Die Stallglocke klingt vertraut.",
    "Die alte Weidespur hat dich zur Herde geführt.",
    "Bekannte Hufe auf der Weide.",
    "Die Herde freut sich über deine Rückkehr.",
    "Die Weide fühlt sich gleich wieder vertraut an.",
    "Ein bekanntes Muh schallt über die Weide.",
    "Die Herde macht dir wieder Platz.",
    "Schön, dass du den Weg zurück gefunden hast.",
    "Die KuhMuhs erkennen dich sofort wieder.",
    "Dein Platz in der Herde ist noch frei.",
    "Die Weide begrüßt ein vertrautes Gesicht.",
    "Zurück bei den KuhMuhs - das passt doch wie Huf auf Weide.",
    "Die Herde ist wieder ein Stück vollständiger.",
    "Ein vertrautes Mitglied kehrt auf die Weide zurück.",
    "Die Stallglocke läutet zur Wiedersehens-Muh!",
    "Schön, dass du wieder Teil unserer Herde bist.",
)

WELCOME_TITLES = (
    "<:muhKuh:1207038544510586890> Willkommen in der Herde!",
    "<:muhKuh:1207038544510586890> Ein herzliches Muh!",
    "<:muhKuh:1207038544510586890> Schön, dass du da bist!",
    "<:muhKuh:1207038544510586890> Die Herde begrüßt dich!",
    "<:muhKuh:1207038544510586890> Willkommen auf der Weide!",
    "<:muhKuh:1207038544510586890> Neues Mitglied in der Herde!",
)

WELCOME_BACK_TITLES = (
    "<:muhKuh:1207038544510586890> Willkommen zurück!",
    "<:muhKuh:1207038544510586890> Schön, dich wiederzusehen!",
    "<:muhKuh:1207038544510586890> Die Herde hat dich vermisst!",
    "<:muhKuh:1207038544510586890> Zurück auf der Weide!",
    "<:muhKuh:1207038544510586890> Ein vertrautes Muh kehrt zurück!",
    "<:muhKuh:1207038544510586890> Wieder da bei den KuhMuhs!",
)

HOLY_COW_TITLES = (
    "✨ HOLY COW! ✨",
    "✨ Die Legendenglocke der Weide erklingt ✨",
    "✨ Die Mythen sind wahr: Die Holy Cow ist da ✨",
    "✨ Ein uraltes Muh durch die Nacht ✨",
    "✨ Die Weide hält den Atem an ✨",
)

HOLY_COW_LINES = (
    "<:muhKuh:1207038544510586890> Ein legendäres Muh durchzieht die Weide.",
    "<:muhKuh:1207038544510586890> Die Weide glüht, als die Mythen wahr werden.",
    "<:muhKuh:1207038544510586890> Der Stall ist still, denn die Holy Cow ist erschienen.",
    "<:muhKuh:1207038544510586890> Ein uraltes Muh erinnert die Herde an alte Zeiten.",
    "<:muhKuh:1207038544510586890> Die Nacht auf der Weide wird von einer Legende beherrscht.",
    "<:muhKuh:1207038544510586890> Die Herde hält den Atem an.",
    "<:muhKuh:1207038544510586890> Die Legende der Weide ist wahr geworden.",
    "<:muhKuh:1207038544510586890> Der Stall flüstert noch immer von der Holy Cow.",
    "<:muhKuh:1207038544510586890> Die Mythen sind wieder lebendig.",
    "<:muhKuh:1207038544510586890> Die Weide lauscht noch immer auf das seltene Muh.",
)


def pick(options, previous):
    return random.choice([value for value in options if value != previous] or options)


def build_welcome(mention: str, returning: bool, media: list[str], settings: dict):
    previous_url = settings.get("last_welcome_media_url")
    special = (
        random.random() < WELCOME_HOLY_COW_CHANCE and previous_url != WELCOME_HOLY_COW_IMAGE_URL
    )
    if special:
        titles, lines = HOLY_COW_TITLES, HOLY_COW_LINES
        url = WELCOME_HOLY_COW_IMAGE_URL
        footer = "✨ KuhMuh • Die Holy Cow ist erschienen ✨"
    else:
        titles, lines = (
            (WELCOME_BACK_TITLES, WELCOME_BACK_LINES)
            if returning
            else (WELCOME_TITLES, WELCOME_LINES)
        )
        url = pick(media, previous_url) if media else WELCOME_IMAGE_URL
        footer = "KuhMuh • Eine Kuh macht Muh, viele Kühe machen Muuuuuhhh!"
    title = pick(titles, settings.get("last_welcome_title"))
    text = pick(lines, settings.get("last_welcome_text"))
    if special:
        description = f"## {title}\n\n**{text}**\n\n{mention}"
    else:
        description = f"# {title}\n\n{text}\n\nSchön, dass du {'wieder ' if returning else ''}da bist, {mention}!"
    embed = discord.Embed(
        description=description, color=discord.Color.gold() if special else discord.Color.green()
    )
    embed.set_image(url=url)
    embed.set_footer(text=footer)
    return embed, {
        "last_welcome_media_url": url,
        "last_welcome_title": title,
        "last_welcome_text": text,
    }
