"""Rules for the visual, narrator-led Kimim Ben game."""
import pytest

from src.games import identity_game as game


CARDS = (
    {"id": "job_farmer", "category": "profession", "name": "Çiftçi", "aliases": ["ciftci"],
     "clues": ["Toprakla çalışırım", "Ürün yetiştiririm", "Mevsimler önemlidir",
               "Tarlada bulunurum", "Bazen elimde tırpan olur"], "image": "farmer.jpg"},
    {"id": "celeb_acun", "category": "celebrity", "name": "Acun Ilıcalı", "aliases": ["acun ilicali"],
     "clues": ["Medya sektöründeyim", "Programlarla tanınırım", "Bir kanalım var",
               "Yarışmalar hazırladım", "Acun Firarda'yı sundum"], "image": "acun.jpg"},
)


def test_human_round_waits_for_narrator_delivery_and_keeps_card_private():
    state = game.new(chat_id=-100, thread_id=12, owner_id=4, now=100)
    state = game.configure(state, user_id=4, mode="human", category="mixed", now=101)
    state = game.start(state, user_id=4, cards=CARDS, now=102)
    assert state["phase"] == "awaiting_card"
    assert state["deadline"] is None
    assert game.card_for(state, user_id=4, cards=CARDS)["name"] not in str(game.public_view(state))
    with pytest.raises(ValueError):
        game.card_for(state, user_id=5, cards=CARDS)
    assert game.card_for(state, user_id=4, cards=CARDS)["id"] == state["card_id"]
    state = game.mark_delivered(state, user_id=4, now=110)
    assert state["phase"] == "playing"
    assert state["deadline"] == 210


def test_first_correct_guesser_scores_and_becomes_next_narrator():
    state = game.new(chat_id=-100, thread_id=None, owner_id=4, now=100)
    state = game.start(state, user_id=4, cards=CARDS[:1], now=101)
    state = game.mark_delivered(state, user_id=4, now=102)
    state = game.guess(state, user_id=5, user_name="Beş", text="ciftci", cards=CARDS, now=110)
    assert state["phase"] == "result"
    assert state["winner_id"] == 5
    assert state["scores"] == {"5": 6, "4": 2}
    with pytest.raises(ValueError):
        game.guess(state, user_id=6, user_name="Altı", text="Çiftçi", cards=CARDS, now=111)
    state = game.advance(state, cards=CARDS, now=114)
    assert state["narrator_id"] == 5
    assert state["phase"] == "awaiting_card"
    assert state["card_id"] != "job_farmer"


def test_bot_clues_do_not_reset_human_idle_clock_and_timeout_waits():
    state = game.new(chat_id=-100, thread_id=12, owner_id=4, now=100)
    state = game.configure(state, user_id=4, mode="bot", category="profession", now=101)
    state = game.start(state, user_id=4, cards=CARDS, now=102)
    assert state["phase"] == "playing"
    assert game.due_clues(state, now=142) == (0, 1, 2)
    assert state["last_human_at"] == 102
    state = game.advance(state, cards=CARDS, now=203)
    assert state["phase"] == "waiting_next"
    assert state["last_human_at"] == 102
    state = game.advance(state, cards=CARDS, now=403)
    assert state["phase"] == "finished"


def test_turkish_answer_alias_and_rate_limit():
    state = game.new(chat_id=-100, thread_id=None, owner_id=4, now=100)
    state = game.configure(state, user_id=4, mode="bot", category="celebrity", now=101)
    state = game.start(state, user_id=4, cards=CARDS, now=102)
    state = game.guess(state, user_id=5, user_name="Beş", text="başka", cards=CARDS, now=103)
    with pytest.raises(ValueError):
        game.guess(state, user_id=5, user_name="Beş", text="Acun Ilıcalı", cards=CARDS, now=104)
    state = game.guess(state, user_id=5, user_name="Beş", text="acun ilicali", cards=CARDS, now=106)
    assert state["winner_id"] == 5


def test_timeout_volunteer_first_claim_and_card_never_leaks():
    state = game.new(chat_id=-100, thread_id=None, owner_id=4, now=100)
    state = game.start(state, user_id=4, cards=CARDS[:1], now=101)
    state = game.mark_delivered(state, user_id=4, now=102)
    state = game.advance(state, cards=CARDS, now=203)
    assert state["phase"] == "waiting_volunteer"
    assert "Çiftçi" in state["result_answer"]
    assert "image" not in str(game.public_view(state))
    state = game.volunteer(state, user_id=7, user_name="Yedi", cards=CARDS, now=205)
    assert state["narrator_id"] == 7
    with pytest.raises(ValueError):
        game.volunteer(state, user_id=8, user_name="Sekiz", cards=CARDS, now=205)


def test_single_category_deck_restarts_only_after_every_card_was_used():
    state = game.new(chat_id=-100, thread_id=None, owner_id=4, now=100)
    state = game.configure(state, user_id=4, mode="bot", category="profession", now=101)
    state = game.start(state, user_id=4, cards=CARDS, now=102)
    state = game.advance(state, cards=CARDS, now=203)
    state = game.next_bot_round(state, user_id=4, cards=CARDS, now=204)
    assert state["card_id"] == "job_farmer"
    assert state["used_card_ids"] == ["job_farmer"]
