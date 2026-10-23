"""Durable Kimim Ben v2 transitions and round-based score settlement."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import secrets
import time

from src.games import identity_game as rules
from src.observability.metrics import MetricsRegistry


class IdentityGameService:
    def __init__(self, repository, *, cards, leaderboard=None, economy=None, metrics=None):
        self.repository = repository
        self.cards = tuple(cards)
        self.leaderboard = leaderboard
        self.economy = economy
        self.metrics = metrics if metrics is not None else MetricsRegistry()
        self._locks: dict[tuple[int, int | None], asyncio.Lock] = {}

    @staticmethod
    def key(thread_id=None):
        return "kimim_ben_v2" if thread_id is None else f"kimim_ben_v2_t{int(thread_id)}"

    @staticmethod
    def legacy_key(thread_id=None):
        return "kimim_ben" if thread_id is None else f"kimim_ben_t{int(thread_id)}"

    def _lock(self, chat_id, thread_id):
        return self._locks.setdefault((int(chat_id), thread_id), asyncio.Lock())

    @staticmethod
    def _b36(value):
        value = int(value)
        result = ""
        while value:
            value, digit = divmod(value, 36)
            result = "0123456789abcdefghijklmnopqrstuvwxyz"[digit] + result
        return result or "0"

    async def current(self, *, chat_id, thread_id=None):
        return await self.repository.get_game_state(int(chat_id), self.key(thread_id))

    async def open(self, *, chat_id, thread_id=None, owner_id, owner_name="", now=None):
        clock = time.time() if now is None else float(now)
        async with self._lock(chat_id, thread_id):
            for _ in range(10):
                state = await self.current(chat_id=chat_id, thread_id=thread_id)
                if state and state["phase"] not in rules.TERMINAL:
                    self.metrics.inc("identity_game_existing_total")
                    return "existing", state
                if state and state.get("score_pending"):
                    raise ValueError("identity_settlement_pending")
                old = await self.repository.get_game_state(int(chat_id), self.legacy_key(thread_id))
                if old and old.get("phase") not in {"finished", "cancelled"}:
                    raise ValueError("identity_legacy_active")
                fresh = rules.new(chat_id=chat_id, thread_id=thread_id,
                                  owner_id=owner_id, owner_name=owner_name, now=clock)
                fresh["leaderboard_required"] = self.leaderboard is not None
                fresh["economy_required"] = self.economy is not None
                if state is None:
                    saved = await self.repository.create_game_state_if_absent(
                        int(chat_id), self.key(thread_id), fresh)
                else:
                    fresh["version"] = state["version"] + 1
                    saved = await self.repository.compare_and_save_game_state(
                        int(chat_id), self.key(thread_id), fresh,
                        expected_version=state["version"])
                if saved:
                    self.metrics.inc("identity_game_open_total")
                    return "created", fresh
        raise RuntimeError("identity_state_conflict")

    async def act(self, *, chat_id, thread_id=None, action_id, action, user_id=0,
                  user_name="Oyuncu", text=None, value=None, moderator=False,
                  expected_round=None, now=None):
        if not action_id or len(str(action_id)) > 180:
            raise ValueError("identity_invalid_action")
        clock = time.time() if now is None else float(now)
        async with self._lock(chat_id, thread_id):
            for _ in range(10):
                state = await self.current(chat_id=chat_id, thread_id=thread_id)
                if state is None:
                    raise ValueError("identity_not_found")
                if expected_round is not None and int(expected_round) != state["round_no"]:
                    raise ValueError("identity_stale_round")
                if action_id in state.get("processed_actions", []):
                    self.metrics.inc("identity_game_duplicate_action_total")
                    return "duplicate", state
                if action == "configure":
                    result = rules.configure(state, user_id=user_id,
                                             mode=(value or {}).get("mode"),
                                             category=(value or {}).get("category"), now=clock)
                elif action == "start":
                    result = rules.start(state, user_id=user_id, cards=self.cards, now=clock)
                elif action == "delivered":
                    result = rules.mark_delivered(state, user_id=user_id, now=clock)
                elif action == "guess":
                    result = rules.guess(state, user_id=user_id, user_name=user_name,
                                         text=text, cards=self.cards, now=clock)
                elif action == "clue":
                    result = rules.human_clue(state, user_id=user_id, text=text,
                                              cards=self.cards, now=clock)
                elif action == "clue_sent":
                    result = rules.mark_clue_sent(state, index=int(value))
                elif action == "pass":
                    result = rules.pass_round(state, user_id=user_id, cards=self.cards, now=clock)
                elif action == "volunteer":
                    result = rules.volunteer(state, user_id=user_id, user_name=user_name,
                                             cards=self.cards, now=clock)
                elif action == "next":
                    result = rules.next_bot_round(state, user_id=user_id, cards=self.cards, now=clock)
                elif action == "stop":
                    result = rules.stop(state, user_id=user_id, moderator=moderator, now=clock)
                elif action == "clock":
                    result = rules.advance(state, cards=self.cards, now=clock)
                else:
                    raise ValueError("identity_invalid_action")
                if result is state:
                    return "ignored", state
                result["processed_actions"] = [*state.get("processed_actions", []), str(action_id)][-1024:]
                if result["version"] != state["version"] + 1:
                    raise RuntimeError("identity_invalid_transition")
                saved = await self.repository.compare_and_save_game_state(
                    int(chat_id), self.key(thread_id), result,
                    expected_version=state["version"])
                if saved:
                    self.metrics.inc("identity_game_action_total")
                    return "applied", result
        raise RuntimeError("identity_state_conflict")

    def card_for(self, state, *, user_id):
        return rules.card_for(state, user_id=user_id, cards=self.cards)

    async def claim_card_delivery(self, *, chat_id, thread_id=None, user_id, now=None):
        clock = time.time() if now is None else float(now)
        async with self._lock(chat_id, thread_id):
            for _ in range(8):
                state = await self.current(chat_id=chat_id, thread_id=thread_id)
                if not state:
                    raise ValueError("identity_not_found")
                rules.card_for(state, user_id=user_id, cards=self.cards)
                if state["phase"] != "awaiting_card":
                    return None
                if float(state.get("private_claim_until") or 0) > clock:
                    return None
                result = dict(state, version=state["version"] + 1,
                              private_claim_until=clock + 20, private_retry_at=clock + 20)
                if await self.repository.compare_and_save_game_state(
                    int(chat_id), self.key(thread_id), result,
                    expected_version=state["version"]):
                    return result
        raise RuntimeError("identity_state_conflict")

    async def mint_card_invite(self, *, chat_id, thread_id=None, user_id, now=None):
        clock = time.time() if now is None else float(now)
        token = secrets.token_urlsafe(8)
        digest = hashlib.sha256(token.encode()).hexdigest()
        async with self._lock(chat_id, thread_id):
            for _ in range(8):
                state = await self.current(chat_id=chat_id, thread_id=thread_id)
                if (not state or state["phase"] != "awaiting_card" or
                        state["narrator_id"] != int(user_id)):
                    raise ValueError("identity_card_forbidden")
                result = dict(state, version=state["version"] + 1,
                              dm_invite={"hash": digest, "user_id": int(user_id),
                                         "round_no": state["round_no"], "expires_at": clock + 60})
                if await self.repository.compare_and_save_game_state(
                    int(chat_id), self.key(thread_id), result,
                    expected_version=state["version"]):
                    payload = "_".join(("kb", self._b36(abs(chat_id)),
                                        self._b36(thread_id or 0), self._b36(user_id),
                                        self._b36(state["round_no"]), token))
                    if len(payload.encode()) > 64:
                        raise ValueError("identity_invite_too_long")
                    return payload
        raise RuntimeError("identity_state_conflict")

    async def resolve_card_invite(self, payload, *, user_id, now=None):
        try:
            prefix, group, topic, target, round_no, token = str(payload).split("_", 5)
            if prefix != "kb" or int(target, 36) != int(user_id) or not token:
                return None
            chat_id, thread_id = -int(group, 36), int(topic, 36) or None
            round_no = int(round_no, 36)
        except (ValueError, TypeError):
            return None
        state = await self.current(chat_id=chat_id, thread_id=thread_id)
        invite = (state or {}).get("dm_invite") or {}
        clock = time.time() if now is None else float(now)
        if (not state or state["phase"] != "awaiting_card" or
                state["narrator_id"] != int(user_id) or state["round_no"] != round_no or
                invite.get("user_id") != int(user_id) or invite.get("round_no") != round_no or
                clock >= float(invite.get("expires_at", 0)) or
                not hmac.compare_digest(str(invite.get("hash", "")),
                                        hashlib.sha256(token.encode()).hexdigest())):
            return None
        return chat_id, thread_id

    async def annotate(self, *, chat_id, thread_id=None, expected_version, **fields):
        """Store transport receipts without replacing a newer game transition."""
        async with self._lock(chat_id, thread_id):
            state = await self.current(chat_id=chat_id, thread_id=thread_id)
            if state is None or state["version"] != expected_version:
                return False
            result = dict(state, **fields, version=state["version"] + 1)
            return await self.repository.compare_and_save_game_state(
                int(chat_id), self.key(thread_id), result,
                expected_version=state["version"])

    async def settle(self, *, chat_id, thread_id=None):
        async with self._lock(chat_id, thread_id):
            for _ in range(10):
                state = await self.current(chat_id=chat_id, thread_id=thread_id)
                if not state or not state.get("pending_rewards"):
                    return
                if ((state.get("leaderboard_required") and self.leaderboard is None) or
                        (state.get("economy_required") and self.economy is None)):
                    raise RuntimeError("identity_reward_store_unavailable")
                reward = state["pending_rewards"][0]
                base = f"kimim_ben:{chat_id}:{state['session_id']}:{reward['round_no']}"
                if self.leaderboard:
                    await self.leaderboard.record_score(
                        user_id=reward["winner_id"], chat_id=int(chat_id),
                        game_type="kimim_ben", score=reward["winner_points"] * 10,
                        user_name=reward["winner_name"], event_id=f"{base}:winner")
                    if reward["narrator_id"] is not None:
                        await self.leaderboard.record_score(
                            user_id=reward["narrator_id"], chat_id=int(chat_id),
                            game_type="kimim_ben", score=20,
                            event_id=f"{base}:narrator")
                if self.economy:
                    await self.economy.credit(
                        reward["winner_id"], int(chat_id), max(1, reward["winner_points"] // 2),
                        reason="kimim_ben_reward", event_id=f"coin:{base}:winner")
                result = dict(state, version=state["version"] + 1,
                              pending_rewards=state["pending_rewards"][1:],
                              score_pending=len(state["pending_rewards"]) > 1)
                saved = await self.repository.compare_and_save_game_state(
                    int(chat_id), self.key(thread_id), result,
                    expected_version=state["version"])
                if not saved:
                    continue
                self.metrics.inc("identity_game_round_settled_total")
