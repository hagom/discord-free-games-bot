"""Persistencia de juegos ya notificados para evitar duplicados."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from free_games_bot.fetcher import FreeGame

GameStateEntry = dict[str, str]
SentGamesMap = dict[str, GameStateEntry]


def load_state(path: Path) -> SentGamesMap:
    """Carga el mapa de juegos enviados desde JSON, o devuelve vacío si no existe."""
    if not path.exists():
        return {}

    content = path.read_text(encoding="utf-8").strip()
    if not content:
        return {}

    data = json.loads(content)
    if not isinstance(data, dict):
        return {}

    games = data.get("games", {})
    if not isinstance(games, dict):
        return {}

    return {str(k): dict(v) for k, v in games.items() if isinstance(v, dict)}


def save_state(path: Path, games: SentGamesMap) -> None:
    """Guarda el estado ordenado y formateado en disco."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"games": games}
    serialized = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    path.write_text(serialized, encoding="utf-8")


def mark_sent(
    games_state: SentGamesMap,
    game: FreeGame,
    now_iso: str | None = None,
) -> None:
    """Registra un juego como notificado en el diccionario de estado."""
    timestamp = now_iso or datetime.now(UTC).replace(microsecond=0).isoformat()
    games_state[str(game.id)] = {
        "title": game.title,
        "store": game.store,
        "sent_at": timestamp,
    }
