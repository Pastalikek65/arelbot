from src.games.puzzle_catalog import PUZZLES, puzzle_key_from_storage
from src.handlers.puzzle_suite import PuzzleSuite
from types import SimpleNamespace
from unittest.mock import AsyncMock


def test_new_storage_routes_to_visual_identity_adapter():
    entry = next(row for row in PUZZLES if row.key == "kimim_ben")
    assert entry.family == "identity_game"
    assert entry.min_players == 1
    assert puzzle_key_from_storage("kimim_ben_v2_t12") == "kimim_ben"
    assert puzzle_key_from_storage("kimim_ben_v2") == "kimim_ben"


async def test_normal_group_guess_reaches_identity_game_without_join():
    state = {"phase": "playing", "round_no": 1}
    adapter = SimpleNamespace(service=SimpleNamespace(current=AsyncMock(return_value=state)),
                              on_text=AsyncMock(return_value=True))
    suite = PuzzleSuite({"kimim_ben": adapter}, repository=None)
    message = SimpleNamespace(message_thread_id=None, reply_to_message=None)
    update = SimpleNamespace(effective_message=message,
                             effective_chat=SimpleNamespace(id=-100),
                             effective_user=SimpleNamespace(id=8))
    assert await suite.on_text(update, None, "çiftçi")
    adapter.on_text.assert_awaited_once()


async def test_reply_to_unrelated_message_is_not_treated_as_guess():
    state = {"phase": "playing", "panel_message_id": 50}
    adapter = SimpleNamespace(service=SimpleNamespace(current=AsyncMock(return_value=state)),
                              on_text=AsyncMock(return_value=True))
    suite = PuzzleSuite({"kimim_ben": adapter}, repository=None)
    message = SimpleNamespace(is_topic_message=False,
                              reply_to_message=SimpleNamespace(message_id=49))
    update = SimpleNamespace(effective_message=message,
                             effective_chat=SimpleNamespace(id=-100),
                             effective_user=SimpleNamespace(id=8))
    assert not await suite.on_text(update, None, "çiftçi")
    adapter.on_text.assert_not_awaited()


async def test_identity_route_uses_existing_batched_metadata_read():
    state = {"phase": "playing", "panel_message_id": 50}
    adapter = SimpleNamespace(service=SimpleNamespace(current=AsyncMock(return_value=state)),
                              on_text=AsyncMock(return_value=True))
    repository = SimpleNamespace(list_active_puzzle_routes=AsyncMock(return_value=[
        {"game_type": "kimim_ben_v2_t12", "state": state}]))
    suite = PuzzleSuite({"kimim_ben": adapter}, repository=repository)
    update = SimpleNamespace(
        effective_message=SimpleNamespace(is_topic_message=True, message_thread_id=12,
                                          reply_to_message=None),
        effective_chat=SimpleNamespace(id=-100),
        effective_user=SimpleNamespace(id=8))
    assert await suite.on_text(update, None, "çiftçi")
    repository.list_active_puzzle_routes.assert_awaited_once()
    adapter.service.current.assert_not_awaited()
