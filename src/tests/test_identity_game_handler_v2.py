from copy import deepcopy
import asyncio

import pytest

from src.handlers.identity_game_handler import IdentityGameHandler
from src.services.identity_game_service import IdentityGameService


CARDS = ({"id": "job_farmer", "category": "profession", "name": "Çiftçi",
          "aliases": ["ciftci"], "clues": ["Toprak"] * 5,
          "image": "assets/identity_game/farmer.jpg"},)


class Repo:
    def __init__(self): self.rows = {}
    async def get_game_state(self, chat_id, game_type): return deepcopy(self.rows.get((chat_id, game_type)))
    async def create_game_state_if_absent(self, chat_id, game_type, state):
        self.rows[(chat_id, game_type)] = deepcopy(state)
        return True
    async def compare_and_save_game_state(self, chat_id, game_type, state, *, expected_version):
        if self.rows[(chat_id, game_type)]["version"] != expected_version: return False
        self.rows[(chat_id, game_type)] = deepcopy(state)
        return True


class Bot:
    def __init__(self): self.sent = []
    async def send_photo(self, **kwargs):
        self.sent.append(kwargs)
        return type("Message", (), {"message_id": 8})()


async def test_nonnarrator_never_gets_card_or_photo():
    service = IdentityGameService(Repo(), cards=CARDS)
    _, state = await service.open(chat_id=-100, owner_id=4, now=100)
    await service.act(chat_id=-100, action_id="start", action="start", user_id=4, now=101)
    bot = Bot()
    handler = IdentityGameHandler(service)
    with pytest.raises(ValueError):
        await handler.deliver_card(bot, chat_id=-100, user_id=5)
    assert bot.sent == []


async def test_automatic_and_button_delivery_do_not_send_duplicate_secret(monkeypatch, tmp_path):
    service = IdentityGameService(Repo(), cards=CARDS)
    await service.open(chat_id=-100, owner_id=4, now=100)
    await service.act(chat_id=-100, action_id="start", action="start", user_id=4, now=101)
    photo = tmp_path / "farmer.jpg"
    photo.write_bytes(b"test-photo")
    monkeypatch.setattr("src.handlers.identity_game_handler.card_path", lambda card: photo)
    class SlowBot(Bot):
        async def send_photo(self, **kwargs):
            await asyncio.sleep(0.01)
            await super().send_photo(**kwargs)
            return type("Message", (), {"message_id": 8,
                   "photo": [type("Photo", (), {"file_id": "secret-file-id"})()]})()
        async def do_api_request(self, *args, **kwargs):
            raise AssertionError("secret media must not use raw group API")
    bot, handler = SlowBot(), IdentityGameHandler(service)
    await asyncio.gather(
        handler.deliver_card(bot, chat_id=-100, user_id=4),
        handler.deliver_card(bot, chat_id=-100, user_id=4),
    )
    assert len(bot.sent) == 1
    assert bot.sent[0]["protect_content"] is True
