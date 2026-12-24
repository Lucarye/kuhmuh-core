"""Der Katalog enthält die freie Suche und die mitgelieferten Spielpakete."""

from importlib import import_module
from pkgutil import iter_modules

from .generic import GENERIC
from .template import Game, catalogue


def _load_games() -> dict[str, Game]:
    games = [GENERIC]
    for entry in iter_modules(__path__):
        if not entry.ispkg or entry.name.startswith("_") or entry.name == "generic":
            continue
        package = import_module(f".{entry.name}", __name__)
        game = getattr(package, "GAME", None)
        if not isinstance(game, Game):
            raise ValueError(
                f"{package.__name__} muss ein Game unter dem Namen GAME bereitstellen."
            )
        games.append(game)
    return catalogue(*games)


GAMES = _load_games()


def game_for(data: dict) -> Game | None:
    key = data.get("game_key")
    if key is not None:
        return GAMES.get(key) if isinstance(key, str) else None
    # Ältere Posts hatten nur eine Kategorie.
    category = data.get("category")
    return next((g for g in GAMES.values() if category in g.rules.legacy_categories), None)
