"""Punto de entrada CLI para notificar juegos gratis en Discord."""

from __future__ import annotations

import argparse
import logging
import os
import time
from collections.abc import Sequence
from pathlib import Path

from free_games_bot.config import DEFAULT_STATE_PATH
from free_games_bot.discord_webhook import send_game_alert
from free_games_bot.fetcher import fetch_all_free_games
from free_games_bot.state import load_state, mark_sent, save_state

logger = logging.getLogger(__name__)

_BETWEEN_MESSAGES_DELAY_SECONDS = 0.5


def build_parser() -> argparse.ArgumentParser:
    """Crea el parser de argumentos CLI."""
    parser = argparse.ArgumentParser(
        prog="free-games-notify",
        description="Envía alertas a Discord sobre juegos gratis en Epic Games y Steam.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Muestra los juegos nuevos detectados sin enviar alertas ni modificar el estado.",
    )
    parser.add_argument(
        "--state-file",
        type=Path,
        default=DEFAULT_STATE_PATH,
        help=f"Ruta al JSON de juegos ya enviados (por defecto: {DEFAULT_STATE_PATH}).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Máximo número de juegos nuevos a procesar en esta ejecución.",
    )
    return parser


def run(
    webhook_url: str | None,
    state_path: Path,
    dry_run: bool = False,
    mention_role_id: str | None = None,
    limit: int | None = None,
) -> int:
    """Ejecuta el flujo completo de consulta, filtrado, envío y persistencia."""
    clean_webhook = (webhook_url or "").strip()
    if not dry_run and not clean_webhook:
        raise ValueError(
            "Falta DISCORD_WEBHOOK_URL. Configura la variable de entorno o usa --dry-run."
        )

    if limit is not None and limit < 0:
        raise ValueError("--limit debe ser mayor o igual a 0.")

    sent_state = load_state(state_path)
    all_games = fetch_all_free_games()
    new_games = [game for game in all_games if str(game.id) not in sent_state]

    if limit is not None:
        new_games = new_games[:limit]

    if not new_games:
        logger.info("No hay juegos gratis nuevos para notificar.")
        return 0

    if dry_run:
        logger.info("[DRY-RUN] Se encontraron %d juego(s) nuevo(s):", len(new_games))
        for game in new_games:
            logger.info(
                "  - [%s] %s | Valor: %s | Hasta: %s | %s",
                game.store,
                game.title,
                game.worth,
                game.end_date,
                game.url,
            )
        return len(new_games)

    sent_count = 0
    try:
        for index, game in enumerate(new_games):
            send_game_alert(clean_webhook, game, mention_role_id=mention_role_id)
            mark_sent(sent_state, game)
            sent_count += 1
            logger.info("Alerta enviada: [%s] %s (ID %s)", game.store, game.title, game.id)
            if index < len(new_games) - 1:
                time.sleep(_BETWEEN_MESSAGES_DELAY_SECONDS)
    finally:
        if sent_count > 0:
            save_state(state_path, sent_state)

    return sent_count


def cli(argv: Sequence[str] | None = None) -> int:
    """Punto de entrada principal para consola."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    parser = build_parser()
    args = parser.parse_args(argv)

    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL")
    mention_role_id = os.environ.get("DISCORD_MENTION_ROLE_ID")

    try:
        run(
            webhook_url=webhook_url,
            state_path=args.state_file,
            dry_run=args.dry_run,
            mention_role_id=mention_role_id,
            limit=args.limit,
        )
    except Exception as exc:
        logger.error("Error ejecutando el notificador: %s", exc)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(cli())
