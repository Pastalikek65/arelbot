"""Atomic group-game reservation shared by every persistent game start."""
from __future__ import annotations

import time

from src.games.game_slot import active_group_scope, game_is_active


class GameSlotCoordinator:
    def __init__(self, games, slots):
        self.games = games
        self.slots = slots

    @staticmethod
    def _id(scope):
        return f"{scope[0]}:{scope[1] or 0}"

    async def reserve(self, chat_id: int, game_type: str, state: dict, *, now=None) -> bool:
        scope = active_group_scope(chat_id, game_type, state)
        if scope is None:
            return False
        moment = time.time() if now is None else float(now)
        slot_id = self._id(scope)
        for _ in range(10):
            owner = await self.slots.find_one({"_id": slot_id})
            if owner:
                if owner["game_type"] == game_type:
                    return False
                row = await self.games.find_one({"chat_id": int(chat_id),
                                                 "game_type": owner["game_type"]})
                if row and active_group_scope(chat_id, owner["game_type"], row.get("state")) == scope:
                    raise ValueError("game_slot_busy")
                if moment - float(owner.get("claimed_at", 0)) < 30:
                    raise ValueError("game_slot_busy")
                removed = await self.slots.delete_one({"_id": slot_id,
                                                       "game_type": owner["game_type"],
                                                       "claimed_at": owner.get("claimed_at")})
                if removed.deleted_count:
                    continue
                continue
            rows = await self.games.find({"chat_id": int(chat_id)},
                {"_id": 0, "game_type": 1, "state.phase": 1,
                 "state.status": 1, "state.thread_id": 1}).to_list(length=300)
            if any(row.get("game_type") != game_type and
                   active_group_scope(chat_id, row.get("game_type", ""), row.get("state")) == scope
                   for row in rows):
                raise ValueError("game_slot_busy")
            try:
                result = await self.slots.update_one(
                    {"_id": slot_id},
                    {"$setOnInsert": {"game_type": str(game_type), "claimed_at": moment}},
                    upsert=True)
            except Exception as exc:
                if getattr(exc, "code", None) == 11000:
                    continue
                raise
            if result.upserted_id is not None:
                return True
        raise RuntimeError("game_slot_conflict")

    async def release(self, chat_id: int, game_type: str, state: dict) -> bool:
        # A new active session in the same collection may have replaced the
        # terminal session; never delete its reservation from a stale caller.
        if int(chat_id) >= 0 or game_is_active(state):
            return False
        if not callable(getattr(self.slots, "delete_one", None)):
            return False
        topic = state.get("thread_id")
        stored = str(game_type)
        if "_t" in stored and stored.rsplit("_t", 1)[1].isdecimal():
            topic = int(stored.rsplit("_t", 1)[1])
        slot_id = self._id((int(chat_id), int(topic) if topic is not None else None))
        row = await self.games.find_one({"chat_id": int(chat_id), "game_type": stored})
        if row and game_is_active(row.get("state")):
            return False
        result = await self.slots.delete_one({"_id": slot_id, "game_type": stored})
        return bool(result.deleted_count)
