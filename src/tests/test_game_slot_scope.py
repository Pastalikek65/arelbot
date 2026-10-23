from src.games.game_slot import active_group_scope, game_is_active


def test_all_group_games_share_topic_scope_but_private_games_do_not():
    assert active_group_scope(-100, "kimim_ben_v2_t12", {"phase": "playing"}) == (-100, 12)
    assert active_group_scope(-100, "tabu_t12", {"phase": "lobby"}) == (-100, 12)
    assert active_group_scope(-100, "uno", {"status": "lobby", "thread_id": 13}) == (-100, 13)
    assert active_group_scope(-100, "chess", {"status": "playing"}) == (-100, None)
    assert active_group_scope(4, "kimim_ben_v2", {"phase": "playing"}) is None
    assert active_group_scope(-100, "ai_chat", {"phase": "playing"}) is None


def test_terminal_game_releases_scope():
    assert game_is_active({"phase": "lobby"})
    assert game_is_active({"status": "playing"})
    assert not game_is_active({"phase": "finished"})
    assert not game_is_active({"status": "expired"})
    assert not game_is_active({"phase": "playing", "status": "finished"})
