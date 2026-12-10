"""Cliente HTTP para obtener juegos gratis activos desde GamerPower."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from free_games_bot.config import DEFAULT_TIMEOUT_SECONDS, STORE_ENDPOINTS, USER_AGENT

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class FreeGame:
    """Representa una oferta activa de juego gratuito."""

    id: int
    title: str
    store: str
    url: str
    description: str
    worth: str
    end_date: str
    image_url: str | None = None


def _normalize_optional_text(value: Any, fallback: str = "N/A") -> str:
    if value is None:
        return fallback
    text = str(value).strip()
    if not text or text.upper() == "N/A":
        return fallback
    return text


def _parse_giveaway(store: str, raw: Any) -> FreeGame | None:
    if not isinstance(raw, dict):
        return None

    status = raw.get("status")
    if status is not None and str(status).strip().lower() != "active":
        return None

    raw_id = raw.get("id")
    title = str(raw.get("title") or "").strip()
    url = str(raw.get("open_giveaway_url") or "").strip()
    if raw_id is None or not title or not url:
        return None

    try:
        game_id = int(raw_id)
    except (TypeError, ValueError):
        return None

    description = " ".join(str(raw.get("description") or "").split())
    worth = _normalize_optional_text(raw.get("worth"))
    end_date = _normalize_optional_text(raw.get("end_date"))

    image = str(raw.get("image") or "").strip()
    thumbnail = str(raw.get("thumbnail") or "").strip()
    image_url = image or thumbnail or None

    return FreeGame(
        id=game_id,
        title=title,
        store=store,
        url=url,
        description=description,
        worth=worth,
        end_date=end_date,
        image_url=image_url,
    )


def fetch_store_games(
    store: str,
    endpoint: str,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> list[FreeGame]:
    """Consulta una tienda en GamerPower y devuelve sus juegos gratis activos."""
    request = urllib.request.Request(
        endpoint,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        },
        method="GET",
    )

    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))

    # GamerPower devuelve un dict (p. ej. {"status": 0, ...}) cuando no hay ofertas activas.
    if not isinstance(payload, list):
        return []

    games: list[FreeGame] = []
    for item in payload:
        parsed = _parse_giveaway(store, item)
        if parsed is not None:
            games.append(parsed)
    return games


def fetch_all_free_games(
    endpoints: dict[str, str] = STORE_ENDPOINTS,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> list[FreeGame]:
    """Consulta todas las tiendas configuradas y deduplica por ID."""
    if not endpoints:
        return []

    seen_ids: set[int] = set()
    games: list[FreeGame] = []
    successful_stores = 0
    last_error: Exception | None = None

    for store, endpoint in endpoints.items():
        try:
            store_games = fetch_store_games(store, endpoint, timeout=timeout)
            successful_stores += 1
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            logger.warning("No se pudo consultar %s (%s): %s", store, endpoint, exc)
            last_error = exc
            continue

        for game in store_games:
            if game.id in seen_ids:
                continue
            seen_ids.add(game.id)
            games.append(game)

    if successful_stores == 0 and last_error is not None:
        raise last_error

    return games
