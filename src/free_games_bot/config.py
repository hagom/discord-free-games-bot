"""Constantes y configuración por defecto del notificador."""

from pathlib import Path

USER_AGENT = "discord-free-games-bot/1.0 (+https://github.com/hagom/discord-free-games-bot)"
DEFAULT_TIMEOUT_SECONDS = 15
DEFAULT_STATE_PATH = Path("data/sent_games.json")

STORE_ENDPOINTS: dict[str, str] = {
    "Epic Games": "https://www.gamerpower.com/api/giveaways?platform=epic-games-store&type=game",
    "Steam": "https://www.gamerpower.com/api/giveaways?platform=steam&type=game",
}

STORE_COLORS: dict[str, int] = {
    "Epic Games": 0x0078F2,
    "Steam": 0x66C0F4,
}

WEBHOOK_USERNAME = "Juegos Gratis Bot"
