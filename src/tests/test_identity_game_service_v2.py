"""Persistence and reward guarantees for Kimim Ben v2."""
from copy import deepcopy
import asyncio
import pytest

from src.services.identity_game_service import IdentityGameService


CARDS = (
    {"id": "job_farmer", "category": "profession", "name": "Çiftçi", "aliases": ["ciftci"],
     "clues": ["Toprak", "Ekin", "Mevsim", "Tarla", "Tırpan"], "image": "farmer.jpg"},
    {"id": "celeb_acun", "category": "celebrity", "name": "Acun Ilıcalı", "aliases": ["acun ilicali"],
     "clues": ["Medya", "Televizyon", "Yarışma", "TV8", "Acun Firarda"], "image": "acun.jpg"},
)


class Repository:
    def __init__(self):
        self.rows = {}

    async def get_game_state(self, chat_id, game_type):
        return deepcopy(self.rows.get((chat_id, game_type)))

    async def create_game_state_if_absent(self, chat_id, game_type, state):
        if (chat_id, game_type) in self.rows:
            return False
        self.rows[(chat_id, game_type)] = deepcopy(state)
        return True

    async def compare_and_save_game_state(self, chat_id, game_type, state, *, expected_version):
        key = (chat_id, game_type)
        if key not in self.rows or self.rows[key]["version"] != expected_version:
            return False
        self.rows[key] = deepcopy(state)
        return True


class Ledger:
    def __init__(self):
        self.events = set()

    async def record_score(self, *, event_id, **kwargs):
        self.events.add(event_id)


class Economy:
    def __init__(self):
        self.events = set()

    async def credit(self, user_id, chat_id, amount, *, reason, event_id):
        self.events.add(event_id)


async def test_service_keeps_legacy_session_and_settles_each_round_once():
    repository, board, wallet = Repository(), Ledger(), Economy()
    service = IdentityGameService(repository, cards=CARDS, leaderboard=board, economy=wallet)
    repository.rows[(-100, "kimim_ben_t12")] = {"phase": "question"}
    try:
        await service.open(chat_id=-100, thread_id=12, owner_id=4, now=100)
        assert False, "legacy session must block new session"
    except ValueError as exc:
        assert str(exc) == "identity_legacy_active"
    repository.rows[(-100, "kimim_ben_t12")]["phase"] = "finished"
    _, state = await service.open(chat_id=-100, thread_id=12, owner_id=4, now=100)
    _, state = await service.act(chat_id=-100, thread_id=12, action_id="start:1",
                                 action="start", user_id=4, now=101)
    _, state = await service.act(chat_id=-100, thread_id=12, action_id="delivered:1",
                                 action="delivered", user_id=4, now=102)
    card = service.card_for(state, user_id=4)
    _, state = await service.act(chat_id=-100, thread_id=12, action_id="guess:1",
                                 action="guess", user_id=5, user_name="Beş", text=card["name"], now=110)
    status, same = await service.act(chat_id=-100, thread_id=12, action_id="guess:1",
                                     action="guess", user_id=5, user_name="Beş", text=card["name"], now=110)
    assert status == "duplicate" and same["scores"] == state["scores"]
    await service.settle(chat_id=-100, thread_id=12)
    await service.settle(chat_id=-100, thread_id=12)
    assert len(board.events) == 2
    assert len(wallet.events) == 1
    assert service.metrics.counters["identity_game_round_settled_total"] == 1


async def test_card_invite_is_bound_to_narrator_and_round():
    service = IdentityGameService(Repository(), cards=CARDS)
    _, state = await service.open(chat_id=-100, thread_id=12, owner_id=4, now=100)
    _, state = await service.act(chat_id=-100, thread_id=12, action_id="start",
                                 action="start", user_id=4, now=101)
    payload = await service.mint_card_invite(chat_id=-100, thread_id=12,
                                              user_id=4, now=102)
    assert len(payload) <= 64
    assert await service.resolve_card_invite(payload, user_id=5, now=103) is None
    target = await service.resolve_card_invite(payload, user_id=4, now=103)
    assert target == (-100, 12)
    assert await service.resolve_card_invite(payload, user_id=4, now=200) is None


async def test_simultaneous_correct_guesses_award_only_first_winner():
    service = IdentityGameService(Repository(), cards=CARDS)
    await service.open(chat_id=-100, owner_id=4, now=100)
    await service.act(chat_id=-100, action_id="start", action="start", user_id=4, now=101)
    await service.act(chat_id=-100, action_id="delivered", action="delivered", user_id=4, now=102)
    state = await service.current(chat_id=-100)
    answer = service.card_for(state, user_id=4)["name"]
    async def submit(uid):
        try:
            return await service.act(chat_id=-100, action_id=f"guess:{uid}",
                action="guess", user_id=uid, user_name=str(uid), text=answer, now=110)
        except ValueError:
            return None
    results = await asyncio.gather(submit(5), submit(6))
    assert sum(result is not None for result in results) == 1
    final = await service.current(chat_id=-100)
    assert final["winner_id"] in {5, 6}
    assert len(final["pending_rewards"]) == 1


async def test_required_reward_store_outage_keeps_round_pending():
    service = IdentityGameService(Repository(), cards=CARDS,
                                  leaderboard=Ledger(), economy=Economy())
    await service.open(chat_id=-100, owner_id=4, now=100)
    await service.act(chat_id=-100, action_id="start", action="start", user_id=4, now=101)
    await service.act(chat_id=-100, action_id="delivered", action="delivered", user_id=4, now=102)
    state = await service.current(chat_id=-100)
    await service.act(chat_id=-100, action_id="guess", action="guess", user_id=5,
                      user_name="Beş", text=service.card_for(state, user_id=4)["name"], now=110)
    service.leaderboard = None
    with pytest.raises(RuntimeError, match="identity_reward_store_unavailable"):
        await service.settle(chat_id=-100)
    assert (await service.current(chat_id=-100))["score_pending"] is True
