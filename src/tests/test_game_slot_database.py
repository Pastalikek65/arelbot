from copy import deepcopy
from types import SimpleNamespace

import pytest

from src.database import Database


class Cursor:
    def __init__(self, rows): self.rows = rows
    async def to_list(self, length): return deepcopy(self.rows[:length])


class Collection:
    def __init__(self): self.rows = []

    def _match(self, row, query):
        for key, expected in query.items():
            value = row
            for part in key.split("."):
                value = value.get(part) if isinstance(value, dict) else None
            if value != expected:
                return False
        return True

    async def find_one(self, query):
        return next((deepcopy(row) for row in self.rows if self._match(row, query)), None)

    def find(self, query, projection=None):
        return Cursor([row for row in self.rows if self._match(row, query)])

    async def update_one(self, query, update, upsert=False):
        row = next((row for row in self.rows if self._match(row, query)), None)
        if row is None and upsert:
            unique = ("_id",) if "_id" in query else ("chat_id", "game_type")
            if any(all(old.get(key) == query.get(key) for key in unique) for old in self.rows):
                return SimpleNamespace(modified_count=0, upserted_id=None)
            row = {key: query[key] for key in unique}
            row.update(deepcopy(update.get("$setOnInsert", {})))
            row.update(deepcopy(update.get("$set", {})))
            self.rows.append(row)
            return SimpleNamespace(modified_count=0, upserted_id=len(self.rows))
        if row is None:
            return SimpleNamespace(modified_count=0, upserted_id=None)
        row.update(deepcopy(update.get("$set", {})))
        for field in update.get("$unset", {}): row.pop(field, None)
        return SimpleNamespace(modified_count=1, upserted_id=None)

    async def delete_one(self, query):
        row = next((row for row in self.rows if self._match(row, query)), None)
        if row is None: return SimpleNamespace(deleted_count=0)
        self.rows.remove(row)
        return SimpleNamespace(deleted_count=1)


async def test_database_blocks_second_game_in_same_topic_and_releases_terminal(monkeypatch):
    games, slots = Collection(), Collection()
    monkeypatch.setattr(Database, "_db", {"game_states": games, "game_slots": slots})
    repository = object.__new__(Database)
    assert await repository.create_game_state_if_absent(-100, "kimim_ben_v2_t12",
        {"phase": "setup", "thread_id": 12, "version": 0})
    with pytest.raises(ValueError, match="game_slot_busy"):
        await repository.create_game_state_if_absent(-100, "tabu_t12",
            {"phase": "lobby", "thread_id": 12, "version": 0})
    assert await repository.create_game_state_if_absent(-100, "tabu_t13",
        {"phase": "lobby", "thread_id": 13, "version": 0})
    assert await repository.compare_and_save_game_state(-100, "kimim_ben_v2_t12",
        {"phase": "finished", "thread_id": 12, "version": 1}, expected_version=0)
    assert await repository.create_game_state_if_absent(-100, "tabu_t12",
        {"phase": "lobby", "thread_id": 12, "version": 0})
