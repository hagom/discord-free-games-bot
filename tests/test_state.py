from __future__ import annotations

from pathlib import Path

from free_games_bot.fetcher import FreeGame
from free_games_bot.state import load_state, mark_sent, save_state


def test_load_state_returns_empty_when_file_missing(tmp_path: Path) -> None:
    state_path = tmp_path / "missing" / "sent_games.json"
    assert load_state(state_path) == {}


def test_save_and_load_state_preserves_utf8_and_sorted_keys(tmp_path: Path) -> None:
    state_path = tmp_path / "data" / "sent_games.json"
    state: dict[str, dict[str, str]] = {}

    game_b = FreeGame(
        id=200,
        title="Edición Especial: Año Nuevo",
        store="Steam",
        url="https://example.com/200",
        description="",
        worth="$19.99",
        end_date="N/A",
    )
    game_a = FreeGame(
        id=100,
        title="Aventura Épica",
        store="Epic Games",
        url="https://example.com/100",
        description="",
        worth="$9.99",
        end_date="2026-12-20 23:59:00",
    )

    mark_sent(state, game_b, now_iso="2026-12-10T20:00:00+00:00")
    mark_sent(state, game_a, now_iso="2026-12-10T20:01:00+00:00")
    save_state(state_path, state)

    raw_text = state_path.read_text(encoding="utf-8")
    assert "Edición Especial: Año Nuevo" in raw_text
    assert raw_text.endswith("\n")
    assert raw_text.index('"100"') < raw_text.index('"200"')

    reloaded = load_state(state_path)
    assert reloaded == {
        "100": {
            "title": "Aventura Épica",
            "store": "Epic Games",
            "sent_at": "2026-12-10T20:01:00+00:00",
        },
        "200": {
            "title": "Edición Especial: Año Nuevo",
            "store": "Steam",
            "sent_at": "2026-12-10T20:00:00+00:00",
        },
    }
