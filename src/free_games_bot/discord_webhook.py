"""Formateo y envío de alertas mediante Discord Webhooks."""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from typing import Any

from free_games_bot.config import (
    DEFAULT_TIMEOUT_SECONDS,
    STORE_COLORS,
    USER_AGENT,
    WEBHOOK_USERNAME,
)
from free_games_bot.fetcher import FreeGame

logger = logging.getLogger(__name__)

_DEFAULT_EMBED_COLOR = 0x5865F2
_MAX_TITLE_LENGTH = 256
_MAX_DESCRIPTION_LENGTH = 1024


def _truncate(text: str, max_length: int) -> str:
    cleaned = text.strip()
    if len(cleaned) <= max_length:
        return cleaned
    if max_length <= 1:
        return cleaned[:max_length]
    return f"{cleaned[: max_length - 1].rstrip()}…"


def build_embed(game: FreeGame) -> dict[str, Any]:
    """Construye un embed de Discord para un juego gratis."""
    worth_text = game.worth if game.worth != "N/A" else "No especificado"
    end_date_text = game.end_date if game.end_date != "N/A" else "Tiempo limitado"

    embed: dict[str, Any] = {
        "title": _truncate(game.title, _MAX_TITLE_LENGTH),
        "url": game.url,
        "description": _truncate(game.description, _MAX_DESCRIPTION_LENGTH),
        "color": STORE_COLORS.get(game.store, _DEFAULT_EMBED_COLOR),
        "fields": [
            {"name": "Tienda", "value": game.store, "inline": True},
            {"name": "Valor normal", "value": worth_text, "inline": True},
            {"name": "Disponible hasta", "value": end_date_text, "inline": True},
            {"name": "Reclamar", "value": f"[Ir a la oferta]({game.url})", "inline": False},
        ],
        "footer": {"text": "Fuente: GamerPower • Gratis por tiempo limitado"},
    }

    if game.image_url:
        embed["image"] = {"url": game.image_url}

    return embed


def build_webhook_payload(
    game: FreeGame,
    mention_role_id: str | None = None,
) -> dict[str, Any]:
    """Construye el cuerpo JSON completo para enviar al Webhook de Discord."""
    payload: dict[str, Any] = {
        "username": WEBHOOK_USERNAME,
        "embeds": [build_embed(game)],
    }

    role_id = (mention_role_id or "").strip()
    if role_id:
        payload["content"] = f"<@&{role_id}>"

    return payload


def _extract_retry_after(error: urllib.error.HTTPError, default: float = 1.5) -> float:
    try:
        raw_body = error.read()
        if raw_body:
            data = json.loads(raw_body.decode("utf-8"))
            if isinstance(data, dict) and "retry_after" in data:
                return max(0.0, float(data["retry_after"]))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
        pass

    if error.headers:
        header_val = error.headers.get("Retry-After")
        if header_val is not None:
            try:
                return max(0.0, float(header_val))
            except ValueError:
                pass

    return default


def send_game_alert(
    webhook_url: str,
    game: FreeGame,
    mention_role_id: str | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    max_retries: int = 3,
) -> None:
    """Envía un embed de juego gratis a un Webhook de Discord con manejo de rate limit."""
    payload = build_webhook_payload(game, mention_role_id=mention_role_id)
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    for attempt in range(max_retries + 1):
        request = urllib.request.Request(
            webhook_url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = getattr(response, "status", response.getcode())
                if status not in (200, 204):
                    raise RuntimeError(f"Discord devolvió estado inesperado: HTTP {status}")
                return
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < max_retries:
                retry_after = _extract_retry_after(exc)
                logger.warning(
                    "Rate limit 429 de Discord; reintentando en %.2fs (%d/%d).",
                    retry_after,
                    attempt + 1,
                    max_retries,
                )
                time.sleep(retry_after)
                continue
            raise
