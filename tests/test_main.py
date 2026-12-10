from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from free_games_bot.fetcher import FreeGame
from free_games_bot.main import cli, run
from free_games_bot.state import load_state, save_state


def _make_game(game_id: int, store: str = "Epic Games") -> FreeGame:
    return FreeGame(
        id=game_id,
        title=f"Game {game_id}",
        store=store,
        url=f"https://example.com/{game_id}",
        description="Free game description",
        worth="$19.99",
        end_date="2026-12-20 23:59:00",
    )


def test_run_sends_only_new_games_and_updates_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state_path = tmp_path / "sent_games.json"
    save_state(
        state_path,
        {
            "10": {
                "title": "Already Sent",
                "store": "Steam",
                "sent_at": "2026-12-09T12:00:00+00:00",
            }
        },
    )

    games = [_make_game(10, "Steam"), _make_game(20, "Epic Games"), _make_game(30, "Steam")]
    sent_ids: list[int] = []

    monkeypatch.setattr("free_games_bot.main.fetch_all_free_games", lambda: games)
    monkeypatch.setattr("free_games_bot.main.time.sleep", lambda _secs: None)

    def fake_send(
        webhook_url: str,
        game: FreeGame,
        mention_role_id: str | None = None,
    ) -> None:
        assert webhook_url == "https://discord.com/api/webhooks/1/token"
        assert mention_role_id == "999"
        sent_ids.append(game.id)

    monkeypatch.setattr("free_games_bot.main.send_game_alert", fake_send)

    count = run(
        webhook_url="https://discord.com/api/webhooks/1/token",
        state_path=state_path,
        mention_role_id="999",
    )

    assert count == 2
    assert sent_ids == [20, 30]

    updated = load_state(state_path)
    assert set(updated.keys()) == {"10", "20", "30"}


def test_run_dry_run_does_not_require_webhook_or_write_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state_path = tmp_path / "sent_games.json"
    games = [_make_game(50, "Epic Games")]
    send_called = False

    monkeypatch.setattr("free_games_bot.main.fetch_all_free_games", lambda: games)

    def fake_send(*args: Any, **kwargs: Any) -> None:
        nonlocal send_called
        send_called = True

    monkeypatch.setattr("free_games_bot.main.send_game_alert", fake_send)

    count = run(webhook_url=None, state_path=state_path, dry_run=True)

    assert count == 1
    assert send_called is False
    assert not state_path.exists()


def test_run_requires_webhook_without_dry_run(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="DISCORD_WEBHOOK_URL"):
        run(webhook_url=None, state_path=tmp_path / "sent_games.json", dry_run=False)


def test_run_persists_partial_progress_on_second_send_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state_path = tmp_path / "sent_games.json"
    games = [_make_game(1, "Epic Games"), _make_game(2, "Steam")]

    monkeypatch.setattr("free_games_bot.main.fetch_all_free_games", lambda: games)
    monkeypatch.setattr("free_games_bot.main.time.sleep", lambda _secs: None)

    def fake_send(
        webhook_url: str,
        game: FreeGame,
        mention_role_id: str | None = None,
    ) -> None:
        if game.id == 2:
            raise RuntimeError("Webhook error on second game")

    monkeypatch.setattr("free_games_bot.main.send_game_alert", fake_send)

    with pytest.raises(RuntimeError, match="second game"):
        run(webhook_url="https://discord.com/api/webhooks/1/token", state_path=state_path)

    saved = load_state(state_path)
    assert list(saved.keys()) == ["1"]


def test_cli_dry_run_and_missing_webhook_exit_codes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state_path = tmp_path / "sent_games.json"
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    monkeypatch.setattr("free_games_bot.main.fetch_all_free_games", lambda: [_make_game(77)])

    assert cli(["--dry-run", "--state-file", str(state_path)]) == 0
    assert cli(["--state-file", str(state_path)]) == 1
