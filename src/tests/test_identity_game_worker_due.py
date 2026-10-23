from src.database import Database
from src.tests.test_board_recovery_migration import Collection, FakeDatabase


async def test_worker_recovers_due_clue_result_and_human_idle(monkeypatch):
    rows = [
        {"chat_id": -100, "game_type": "kimim_ben_v2_t12", "state": {
            "thread_id": 12, "phase": "playing", "mode": "bot", "deadline": 200,
            "next_clue_at": 90, "last_human_at": 95}},
        {"chat_id": -101, "game_type": "kimim_ben_v2", "state": {
            "phase": "result", "result_until": 90, "last_human_at": 95}},
        {"chat_id": -102, "game_type": "kimim_ben_v2", "state": {
            "phase": "waiting_volunteer", "last_human_at": -250}},
        {"chat_id": -103, "game_type": "kimim_ben_v2", "state": {
            "phase": "finished", "last_human_at": -250}},
    ]
    monkeypatch.setattr(Database, "_db", FakeDatabase(game_states=Collection(rows)))
    due = await object.__new__(Database).list_due_game_states(now=100)
    assert {(row["chat_id"], row["game_type"]) for row in due} == {
        (-100, "kimim_ben_v2_t12"), (-101, "kimim_ben_v2"),
        (-102, "kimim_ben_v2")}
