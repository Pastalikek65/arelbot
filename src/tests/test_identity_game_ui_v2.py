from src.games import identity_game as game
from src.services import identity_game_ui as ui


CARD = {"id": "celeb_acun", "category": "celebrity", "name": "Acun Ilıcalı",
        "aliases": ["acun ilicali"], "clues": ["Medyadayım"] * 5,
        "image": "private-path.jpg", "source_url": "https://example.invalid/private"}


def test_public_panel_never_contains_active_secret_or_source():
    state = game.new(chat_id=-100, thread_id=2, owner_id=4, now=100)
    state = game.start(state, user_id=4, cards=[CARD], now=101)
    rendered = ui.group_text(state, cards=[CARD])
    assert "Acun" not in rendered
    assert "private-path" not in rendered
    assert "example.invalid" not in rendered
    labels = " ".join(button.text for row in ui.group_keyboard(state).inline_keyboard for button in row)
    assert "Görseli al" in labels
    assert "Nasıl oynanır" in labels


def test_scoreboard_uses_player_names_instead_of_numeric_ids():
    state = game.new(chat_id=-100, thread_id=None, owner_id=4, owner_name="Deniz", now=100)
    state = game.start(state, user_id=4, cards=[CARD], now=101)
    state = game.mark_delivered(state, user_id=4, now=102)
    state = game.guess(state, user_id=5, user_name="Ece", text="Acun Ilıcalı", cards=[CARD], now=110)
    text = ui.group_text(state, cards=[CARD])
    assert "Ece: 6" in text
    assert "Deniz: 2" in text


def test_cancelled_setup_has_no_zero_round_label():
    setup = game.new(chat_id=-100, thread_id=None, owner_id=4, now=100)
    cancelled = game.stop(setup, user_id=4, moderator=False, now=101)

    text = ui.group_text(cancelled)

    assert "Kurulum iptal edildi." in text
    assert "Tur 0" not in text
