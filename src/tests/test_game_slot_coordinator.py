import asyncio
from copy import deepcopy
from types import SimpleNamespace

import pytest

from src.storage.game_slot_store import GameSlotCoordinator


class Cursor:
    def __init__(self, rows): self.rows = rows
    async def to_list(self, length): return deepcopy(self.rows[:length])


class Collection:
    def __init__(self, rows=None):
        self.rows = deepcopy(rows or [])
        self.lock = asyncio.Lock()

    async def find_one(self, query, projection=None):
        return next((deepcopy(row) for row in self.rows if
                     all(row.get(key) == value for key, value in query.items())), None)

    def find(self, query, projection=None):
        return Cursor([row for row in self.rows if row.get("chat_id") == query.get("chat_id")])

    async def update_one(self, query, update, upsert=False):
        async with self.lock:
            row = next((row for row in self.rows if all(row.get(k) == v for k, v in query.items())), None)
            if row:
                row.update(update.get("$set", {}))
                return SimpleNamespace(upserted_id=None, modified_count=1)
            if upsert and not any(row.get("_id") == query.get("_id") for row in self.rows):
                self.rows.append(dict(query, **update.get("$setOnInsert", {})))
                return SimpleNamespace(upserted_id=query["_id"], modified_count=0)
            return SimpleNamespace(upserted_id=None, modified_count=0)

    async def delete_one(self, query):
        async with self.lock:
            for index, row in enumerate(self.rows):
                if all(row.get(key) == value for key, value in query.items()):
                    self.rows.pop(index)
                    return SimpleNamespace(deleted_count=1)
            return SimpleNamespace(deleted_count=0)


async def test_legacy_active_game_blocks_same_topic_only():
    games = Collection([{"chat_id": -100, "game_type": "tabu_t12", "state": {"phase": "playing"}}])
    slots = Collection()
    gate = GameSlotCoordinator(games, slots)
    with pytest.raises(ValueError, match="game_slot_busy"):
        await gate.reserve(-100, "kimim_ben_v2_t12", {"phase": "setup", "thread_id": 12}, now=100)
    assert await gate.reserve(-100, "kimim_ben_v2_t13", {"phase": "setup", "thread_id": 13}, now=100)


async def test_concurrent_new_games_have_one_winner_and_terminal_release():
    games, slots = Collection(), Collection()
    gate = GameSlotCoordinator(games, slots)
    async def claim(kind):
        try:
            return await gate.reserve(-100, kind, {"phase": "setup"}, now=100)
        except ValueError:
            return False
    results = await asyncio.gather(claim("kimim_ben_v2"), claim("tabu"))
    assert sum(bool(value) for value in results) == 1
    winner = slots.rows[0]["game_type"]
    games.rows.append({"chat_id": -100, "game_type": winner, "state": {"phase": "finished"}})
    assert await gate.release(-100, winner, {"phase": "finished"})
    assert slots.rows == []
