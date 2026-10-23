"""One active group game per Telegram chat or forum topic."""
from __future__ import annotations

import re

from src.games.puzzle_catalog import PUZZLE_KEYS

EXTRA_GROUP_GAMES = frozenset({
    "uno", "guess_age", "akinator", "connect4", "tictactoe", "gomoku", "chess",
    "kelime_zinciri", "tabu", "casus", "vampir_koylu", "roulette",
    "word_guess", "word_game", "hangman", "kimim_ben_v2", "batak",
})
GROUP_GAME_KEYS = PUZZLE_KEYS | EXTRA_GROUP_GAMES
TERMINAL = frozenset({"finished", "cancelled", "expired", "ended", "stopped",
                      "won", "lost", "closed", "idle"})


def game_is_active(state: dict | None) -> bool:
    if not isinstance(state, dict) or not state:
        return False
    phases = [str(state[key]).lower() for key in ("phase", "status") if state.get(key) is not None]
    return bool(phases) and not any(phase in TERMINAL for phase in phases)


def active_group_scope(chat_id: int, game_type: str, state: dict | None):
    if int(chat_id) >= 0 or not game_is_active(state):
        return None
    stored = str(game_type)
    match = re.fullmatch(r"(.+)_t([0-9]+)", stored)
    base = match.group(1) if match else stored
    if base not in GROUP_GAME_KEYS:
        return None
    topic = int(match.group(2)) if match else state.get("thread_id")
    return int(chat_id), int(topic) if topic is not None else None
