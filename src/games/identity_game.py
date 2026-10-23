"""Pure rules for the visual, narrator-led Kimim Ben game (schema 2)."""
from __future__ import annotations

import secrets
import unicodedata
from copy import deepcopy

ROUND_SECONDS = 100
IDLE_SECONDS = 300
DELIVERY_SECONDS = 60
CLUE_OFFSETS = (0, 20, 40, 60, 80)
TERMINAL = frozenset({"finished", "cancelled"})
CATEGORIES = frozenset({"profession", "celebrity", "mixed"})
MODES = frozenset({"human", "bot"})


def normalize(text: str) -> str:
    value = str(text or "").casefold().translate(str.maketrans("ıİ", "ii"))
    value = "".join(char for char in unicodedata.normalize("NFKD", value)
                    if not unicodedata.combining(char))
    return " ".join("".join(char if char.isalnum() else " " for char in value).split())


def _copy(state: dict) -> dict:
    result = deepcopy(state)
    result["version"] += 1
    return result


def new(*, chat_id: int, thread_id: int | None, owner_id: int, now: float,
        owner_name: str = "") -> dict:
    return {
        "schema_version": 2, "game_key": "kimim_ben", "session_id": secrets.token_hex(6),
        "chat_id": int(chat_id), "thread_id": thread_id, "owner_id": int(owner_id),
        "phase": "setup", "mode": "human", "category": "mixed", "round_no": 0,
        "narrator_id": int(owner_id), "narrator_name": str(owner_name)[:80], "card_id": None,
        "used_card_ids": [], "deadline": None, "delivery_deadline": None,
        "result_until": None, "round_started_at": None, "next_clue_at": None,
        "result_answer": None,
        "winner_id": None, "winner_name": None, "scores": {},
        "player_names": {str(int(owner_id)): str(owner_name)[:40] or f"Oyuncu {owner_id}"},
        "last_guess_at": {},
        "guess_counts": {}, "clues_sent": [], "human_clues": [], "pending_rewards": [],
        "last_human_at": float(now), "panel_message_id": None, "panel_dirty": True,
        "panel_retry_at": 0, "private_delivery": None, "private_claim_until": 0,
        "private_dirty": False,
        "private_retry_at": None, "score_pending": False, "processed_actions": [], "version": 0,
    }


def configure(state: dict, *, user_id: int, mode: str | None = None,
              category: str | None = None, now: float) -> dict:
    if state["phase"] != "setup" or int(user_id) != state["owner_id"]:
        raise ValueError("identity_setup_forbidden")
    if mode is not None and mode not in MODES or category is not None and category not in CATEGORIES:
        raise ValueError("identity_invalid_choice")
    result = _copy(state)
    result["mode"] = mode or result["mode"]
    result["category"] = category or result["category"]
    result["last_human_at"] = float(now)
    result["panel_dirty"] = True
    return result


def _draw(state: dict, cards: tuple[dict, ...] | list[dict]) -> str:
    pool = ([card for card in cards if card["category"] == state["category"]]
            if state["category"] != "mixed" else list(cards))
    available = [card for card in pool if card["id"] not in state["used_card_ids"]]
    if not available:
        available = pool
    category = state["category"]
    if category == "mixed":
        category = "profession" if state["round_no"] % 2 == 0 else "celebrity"
    preferred = [card for card in available if card["category"] == category]
    if not preferred:
        preferred = available if state["category"] == "mixed" else []
    if not preferred:
        raise ValueError("identity_cards_unavailable")
    return secrets.choice(preferred)["id"]


def _next_round(state: dict, cards: tuple[dict, ...] | list[dict], now: float) -> dict:
    result = _copy(state)
    result["card_id"] = _draw(result, cards)
    if result["card_id"] in result["used_card_ids"]:
        result["used_card_ids"] = []
    result["used_card_ids"].append(result["card_id"])
    result["round_no"] += 1
    result["winner_id"] = None
    result["winner_name"] = None
    result["result_answer"] = None
    result["result_until"] = None
    result["round_started_at"] = None
    result["next_clue_at"] = None
    result["deadline"] = None
    result["last_guess_at"] = {}
    result["guess_counts"] = {}
    result["clues_sent"] = []
    result["human_clues"] = []
    result["private_delivery"] = None
    result["private_claim_until"] = 0
    if result["mode"] == "human":
        result["phase"] = "awaiting_card"
        result["delivery_deadline"] = float(now) + DELIVERY_SECONDS
        result["private_dirty"] = True
        result["private_retry_at"] = 0
    else:
        result["phase"] = "playing"
        result["round_started_at"] = float(now)
        result["deadline"] = float(now) + ROUND_SECONDS
        result["next_clue_at"] = float(now)
        result["delivery_deadline"] = None
        result["private_dirty"] = False
        result["private_retry_at"] = None
    result["panel_dirty"] = True
    return result


def start(state: dict, *, user_id: int, cards, now: float) -> dict:
    if state["phase"] != "setup" or int(user_id) != state["owner_id"]:
        raise ValueError("identity_start_forbidden")
    result = _next_round(state, cards, now)
    result["last_human_at"] = float(now)
    return result


def card_for(state: dict, *, user_id: int, cards) -> dict:
    if (state["mode"] != "human" or state["phase"] not in {"awaiting_card", "playing"}
            or int(user_id) != state["narrator_id"]):
        raise ValueError("identity_card_forbidden")
    card = next((row for row in cards if row["id"] == state["card_id"]), None)
    if card is None:
        raise ValueError("identity_cards_unavailable")
    return card


def mark_delivered(state: dict, *, user_id: int, now: float) -> dict:
    if state["phase"] != "awaiting_card" or int(user_id) != state["narrator_id"]:
        raise ValueError("identity_card_forbidden")
    result = _copy(state)
    result["phase"] = "playing"
    result["round_started_at"] = float(now)
    result["deadline"] = float(now) + ROUND_SECONDS
    result["delivery_deadline"] = None
    result["private_delivery"] = {"user_id": int(user_id), "round_no": state["round_no"]}
    result["private_claim_until"] = 0
    result["private_dirty"] = False
    result["private_retry_at"] = None
    result["panel_dirty"] = True
    return result


def due_clues(state: dict, *, now: float) -> tuple[int, ...]:
    if state["phase"] != "playing" or state["mode"] != "bot":
        return ()
    elapsed = max(0, float(now) - state["round_started_at"])
    return tuple(i for i, offset in enumerate(CLUE_OFFSETS)
                 if offset <= elapsed and i not in state["clues_sent"])


def mark_clue_sent(state: dict, *, index: int) -> dict:
    if index not in due_clues(state, now=state["round_started_at"] + CLUE_OFFSETS[index]):
        raise ValueError("identity_clue_not_due")
    result = _copy(state)
    result["clues_sent"].append(index)
    result["next_clue_at"] = (state["round_started_at"] + CLUE_OFFSETS[index + 1]
                              if index + 1 < len(CLUE_OFFSETS) else None)
    result["panel_dirty"] = True
    return result


def human_clue(state: dict, *, user_id: int, text: str, cards, now: float) -> dict:
    if state["phase"] != "playing" or state["mode"] != "human" or int(user_id) != state["narrator_id"]:
        raise ValueError("identity_clue_forbidden")
    raw = " ".join(str(text or "").split())
    if not 4 <= len(raw) <= 200:
        raise ValueError("identity_clue_invalid")
    card = card_for(state, user_id=user_id, cards=cards)
    normalized = normalize(raw)
    if any(normalize(alias) in normalized for alias in [card["name"], *card.get("aliases", [])]
           if len(normalize(alias)) > 3):
        raise ValueError("identity_clue_spoiler")
    result = _copy(state)
    result["human_clues"].append(raw)
    result["last_human_at"] = float(now)
    result["panel_dirty"] = True
    return result


def guess(state: dict, *, user_id: int, user_name: str, text: str, cards, now: float) -> dict:
    if state["phase"] != "playing" or float(now) >= state["deadline"]:
        raise ValueError("identity_guess_closed")
    if state["mode"] == "human" and int(user_id) == state["narrator_id"]:
        raise ValueError("identity_narrator_cannot_guess")
    answer = normalize(text)
    if not answer or len(str(text)) > 80:
        raise ValueError("identity_guess_invalid")
    uid = str(int(user_id))
    if float(now) - state["last_guess_at"].get(uid, -1000) < 3 or state["guess_counts"].get(uid, 0) >= 12:
        raise ValueError("identity_guess_limited")
    result = _copy(state)
    result["last_guess_at"][uid] = float(now)
    result["guess_counts"][uid] = state["guess_counts"].get(uid, 0) + 1
    result["player_names"][uid] = str(user_name)[:40]
    result["last_human_at"] = float(now)
    card = next(row for row in cards if row["id"] == state["card_id"])
    accepted = {normalize(item) for item in [card["name"], *card.get("aliases", [])]}
    if answer not in accepted:
        return result
    band = min(4, int((float(now) - state["round_started_at"]) // 20))
    points = (6, 5, 4, 3, 2)[band]
    result["scores"][uid] = result["scores"].get(uid, 0) + points
    if state["mode"] == "human":
        narrator = str(state["narrator_id"])
        result["scores"][narrator] = result["scores"].get(narrator, 0) + 2
    result["phase"] = "result"
    result["winner_id"] = int(user_id)
    result["winner_name"] = str(user_name)[:80]
    result["result_answer"] = card["name"]
    result["result_until"] = float(now) + 3
    result["deadline"] = None
    result["pending_rewards"].append({"round_no": state["round_no"], "winner_id": int(user_id),
                                        "winner_name": str(user_name)[:80], "winner_points": points,
                                        "narrator_id": state["narrator_id"] if state["mode"] == "human" else None})
    result["score_pending"] = True
    result["panel_dirty"] = True
    return result


def advance(state: dict, *, cards, now: float) -> dict:
    if state["phase"] in TERMINAL:
        return state
    if float(now) >= state["last_human_at"] + IDLE_SECONDS:
        result = _copy(state)
        result["phase"] = "finished"
        result["deadline"] = None
        result["panel_dirty"] = True
        return result
    if (state["phase"] == "awaiting_card" and float(now) >= state["delivery_deadline"]
            and float(now) >= float(state.get("private_claim_until") or 0)):
        result = _copy(state)
        result["phase"] = "waiting_volunteer"
        result["delivery_deadline"] = None
        result["private_dirty"] = False
        result["private_retry_at"] = None
        result["panel_dirty"] = True
        return result
    if state["phase"] == "playing" and float(now) >= state["deadline"]:
        result = _copy(state)
        card = next(row for row in cards if row["id"] == state["card_id"])
        result["result_answer"] = card["name"]
        result["phase"] = "waiting_volunteer" if state["mode"] == "human" else "waiting_next"
        result["deadline"] = None
        result["panel_dirty"] = True
        return result
    if state["phase"] == "result" and float(now) >= state["result_until"]:
        result = _next_round(state, cards, now)
        if state["mode"] == "human":
            result["narrator_id"] = state["winner_id"]
            result["narrator_name"] = state["winner_name"]
        return result
    return state


def volunteer(state: dict, *, user_id: int, user_name: str, cards, now: float) -> dict:
    if state["phase"] != "waiting_volunteer" or state["mode"] != "human":
        raise ValueError("identity_volunteer_closed")
    result = _next_round(state, cards, now)
    result["narrator_id"] = int(user_id)
    result["narrator_name"] = str(user_name)[:80]
    result["player_names"][str(int(user_id))] = str(user_name)[:40]
    result["last_human_at"] = float(now)
    return result


def next_bot_round(state: dict, *, user_id: int, cards, now: float) -> dict:
    if state["phase"] != "waiting_next" or state["mode"] != "bot":
        raise ValueError("identity_next_closed")
    result = _next_round(state, cards, now)
    result["last_human_at"] = float(now)
    return result


def pass_round(state: dict, *, user_id: int, cards, now: float) -> dict:
    if state["phase"] != "playing" or state["mode"] != "human" or state["narrator_id"] != int(user_id):
        raise ValueError("identity_pass_forbidden")
    card = card_for(state, user_id=user_id, cards=cards)
    result = _copy(state)
    result["phase"] = "waiting_volunteer"
    result["result_answer"] = card["name"]
    result["deadline"] = None
    result["last_human_at"] = float(now)
    result["panel_dirty"] = True
    return result


def stop(state: dict, *, user_id: int, moderator: bool, now: float) -> dict:
    if int(user_id) != state["owner_id"] and not moderator:
        raise ValueError("identity_stop_forbidden")
    if state["phase"] in TERMINAL:
        return state
    result = _copy(state)
    result["phase"] = "finished"
    result["deadline"] = None
    result["last_human_at"] = float(now)
    result["panel_dirty"] = True
    return result


def public_view(state: dict) -> dict:
    """Explicit allowlist: no answer or media metadata before round resolution."""
    view = {key: deepcopy(state[key]) for key in (
        "phase", "mode", "category", "round_no", "narrator_id", "narrator_name",
        "winner_id", "winner_name", "scores", "player_names", "clues_sent", "human_clues")}
    if state["phase"] in {"result", "waiting_volunteer", "waiting_next", "finished"}:
        view["result_answer"] = state["result_answer"]
    return view
