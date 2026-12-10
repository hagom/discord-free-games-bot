from __future__ import annotations

import io
import json
import urllib.error
from typing import Any

import pytest

from free_games_bot.fetcher import fetch_all_free_games, fetch_store_games


class _DummyResponse:
    def __init__(self, payload: Any) -> None:
        self._data = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self) -> _DummyResponse:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


def test_fetch_store_games_parses_active_and_filters_inactive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = [
        {
            "id": 3879,
            "title": "Skull and Bones Deluxe Edition",
            "open_giveaway_url": "https://www.gamerpower.com/open/skull",
            "description": "Juego   gratis\n  en Epic.",
            "worth": "$39.99",
            "end_date": "2026-12-17 23:59:00",
            "image": "https://example.com/skull.jpg",
            "status": "Active",
        },
        {
            "id": 9999,
            "title": "Expired Game",
            "open_giveaway_url": "https://www.gamerpower.com/open/expired",
            "status": "Expired",
        },
        {
            "id": 1234,
            "title": "Fallback Thumbnail Game",
            "open_giveaway_url": "https://www.gamerpower.com/open/thumb",
            "description": None,
            "worth": "",
            "end_date": None,
            "thumbnail": "https://example.com/thumb.jpg",
        },
    ]

    captured_headers: dict[str, str] = {}

    def fake_urlopen(request: Any, timeout: int = 15) -> _DummyResponse:
        captured_headers.update(dict(request.header_items()))
        return _DummyResponse(payload)

    monkeypatch.setattr("free_games_bot.fetcher.urllib.request.urlopen", fake_urlopen)

    games = fetch_store_games("Epic Games", "https://example.com/epic")

    assert len(games) == 2
    assert games[0].id == 3879
    assert games[0].store == "Epic Games"
    assert games[0].description == "Juego gratis en Epic."
    assert games[0].worth == "$39.99"
    assert games[0].image_url == "https://example.com/skull.jpg"

    assert games[1].id == 1234
    assert games[1].worth == "N/A"
    assert games[1].end_date == "N/A"
    assert games[1].image_url == "https://example.com/thumb.jpg"
    assert "User-agent" in captured_headers


def test_fetch_store_games_returns_empty_on_no_active_dict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_urlopen(request: Any, timeout: int = 15) -> _DummyResponse:
        return _DummyResponse({"status": 0, "status_message": "No active giveaways available"})

    monkeypatch.setattr("free_games_bot.fetcher.urllib.request.urlopen", fake_urlopen)

    assert fetch_store_games("Steam", "https://example.com/steam") == []


def test_fetch_all_free_games_deduplicates_across_stores(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    responses = {
        "https://example.com/epic": [
            {
                "id": 100,
                "title": "Cross Store Game",
                "open_giveaway_url": "https://example.com/100",
                "status": "Active",
            },
            {
                "id": 101,
                "title": "Epic Exclusive",
                "open_giveaway_url": "https://example.com/101",
                "status": "Active",
            },
        ],
        "https://example.com/steam": [
            {
                "id": 100,
                "title": "Cross Store Game",
                "open_giveaway_url": "https://example.com/100",
                "status": "Active",
            },
            {
                "id": 202,
                "title": "Steam Exclusive",
                "open_giveaway_url": "https://example.com/202",
                "status": "Active",
            },
        ],
    }

    def fake_urlopen(request: Any, timeout: int = 15) -> _DummyResponse:
        return _DummyResponse(responses[request.full_url])

    monkeypatch.setattr("free_games_bot.fetcher.urllib.request.urlopen", fake_urlopen)

    games = fetch_all_free_games(
        endpoints={"Epic Games": "https://example.com/epic", "Steam": "https://example.com/steam"}
    )

    assert [game.id for game in games] == [100, 101, 202]
    assert [game.store for game in games] == ["Epic Games", "Epic Games", "Steam"]


def test_fetch_all_free_games_tolerates_single_store_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_urlopen(request: Any, timeout: int = 15) -> _DummyResponse:
        if "epic" in request.full_url:
            raise urllib.error.URLError("timeout")
        return _DummyResponse(
            [
                {
                    "id": 300,
                    "title": "Steam Survival",
                    "open_giveaway_url": "https://example.com/300",
                    "status": "Active",
                }
            ]
        )

    monkeypatch.setattr("free_games_bot.fetcher.urllib.request.urlopen", fake_urlopen)

    games = fetch_all_free_games(
        endpoints={"Epic Games": "https://example.com/epic", "Steam": "https://example.com/steam"}
    )

    assert len(games) == 1
    assert games[0].id == 300
    assert games[0].store == "Steam"


def test_fetch_all_free_games_raises_when_all_stores_fail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_urlopen(request: Any, timeout: int = 15) -> Any:
        raise urllib.error.HTTPError(
            request.full_url,
            503,
            "Service Unavailable",
            hdrs=None,
            fp=io.BytesIO(b""),
        )

    monkeypatch.setattr("free_games_bot.fetcher.urllib.request.urlopen", fake_urlopen)

    with pytest.raises(urllib.error.HTTPError):
        fetch_all_free_games(
            endpoints={
                "Epic Games": "https://example.com/epic",
                "Steam": "https://example.com/steam",
            }
        )
