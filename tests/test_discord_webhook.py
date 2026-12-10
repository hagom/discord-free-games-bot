from __future__ import annotations

import io
import json
import urllib.error
from typing import Any

import pytest

from free_games_bot.config import STORE_COLORS, WEBHOOK_USERNAME
from free_games_bot.discord_webhook import (
    build_embed,
    build_webhook_payload,
    send_game_alert,
)
from free_games_bot.fetcher import FreeGame


def _sample_game(**overrides: Any) -> FreeGame:
    defaults: dict[str, Any] = {
        "id": 1302,
        "title": "Call of Juarez: Gunslinger",
        "store": "Steam",
        "url": "https://www.gamerpower.com/open/call-of-juarez-gunslinger",
        "description": "Arcade western shooter.",
        "worth": "$14.99",
        "end_date": "2026-12-11 23:59:00",
        "image_url": "https://example.com/coj.jpg",
    }
    defaults.update(overrides)
    return FreeGame(**defaults)


def test_build_embed_formats_epic_and_steam_and_na_fields() -> None:
    epic_game = _sample_game(
        store="Epic Games",
        worth="N/A",
        end_date="N/A",
        image_url=None,
    )
    epic_embed = build_embed(epic_game)

    assert epic_embed["color"] == STORE_COLORS["Epic Games"]
    assert "image" not in epic_embed
    fields = {f["name"]: f["value"] for f in epic_embed["fields"]}
    assert fields["Tienda"] == "Epic Games"
    assert fields["Valor normal"] == "No especificado"
    assert fields["Disponible hasta"] == "Tiempo limitado"
    assert fields["Reclamar"] == f"[Ir a la oferta]({epic_game.url})"

    steam_game = _sample_game(store="Steam")
    steam_embed = build_embed(steam_game)
    assert steam_embed["color"] == STORE_COLORS["Steam"]
    assert steam_embed["image"] == {"url": "https://example.com/coj.jpg"}


def test_build_embed_truncates_long_title_and_description() -> None:
    game = _sample_game(title="A" * 300, description="B" * 1500)
    embed = build_embed(game)

    assert len(embed["title"]) <= 256
    assert embed["title"].endswith("…")
    assert len(embed["description"]) <= 1024
    assert embed["description"].endswith("…")


def test_build_webhook_payload_optional_role_mention() -> None:
    game = _sample_game()

    without_role = build_webhook_payload(game)
    assert without_role["username"] == WEBHOOK_USERNAME
    assert "content" not in without_role

    with_role = build_webhook_payload(game, mention_role_id=" 123456789 ")
    assert with_role["content"] == "<@&123456789>"


def test_send_game_alert_handles_204_and_retries_429(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    game = _sample_game()
    attempts = 0
    sleep_calls: list[float] = []

    class _Ok204:
        status = 204

        def getcode(self) -> int:
            return 204

        def __enter__(self) -> _Ok204:
            return self

        def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
            return None

    def fake_urlopen(request: Any, timeout: int = 15) -> _Ok204:
        nonlocal attempts
        attempts += 1
        assert dict(request.header_items())["User-agent"].startswith("discord-free-games-bot/")
        if attempts == 1:
            body = json.dumps({"retry_after": 0.25}).encode("utf-8")
            raise urllib.error.HTTPError(
                request.full_url,
                429,
                "Too Many Requests",
                hdrs=None,
                fp=io.BytesIO(body),
            )
        return _Ok204()

    monkeypatch.setattr("free_games_bot.discord_webhook.urllib.request.urlopen", fake_urlopen)
    monkeypatch.setattr(
        "free_games_bot.discord_webhook.time.sleep",
        lambda secs: sleep_calls.append(secs),
    )

    send_game_alert("https://discord.com/api/webhooks/1/abc", game)

    assert attempts == 2
    assert sleep_calls == [0.25]
