"""Telegram-like human match: setup, private card, group answer and rotation."""
from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace
import time
from telegram.error import Forbidden

from src.features.identity_catalog import load_cards
from src.handlers.identity_game_handler import IdentityGameHandler
from src.services.identity_game_service import IdentityGameService
from src.services import identity_game_ui as ui


class Repository:
    def __init__(self): self.rows = {}
    async def get_game_state(self, chat_id, key): return deepcopy(self.rows.get((chat_id, key)))
    async def create_game_state_if_absent(self, chat_id, key, state):
        if (chat_id, key) in self.rows: return False
        self.rows[(chat_id, key)] = deepcopy(state);return True
    async def compare_and_save_game_state(self, chat_id, key, state, *, expected_version):
        old = self.rows.get((chat_id, key))
        if old is None or old["version"] != expected_version:return False
        self.rows[(chat_id, key)] = deepcopy(state);return True


class Bot:
    def __init__(self):
        self.group_messages = []
        self.private_photos = []
        self.next_id = 50

    async def send_message(self, **kwargs):
        self.next_id += 1
        self.group_messages.append(kwargs)
        return SimpleNamespace(message_id=self.next_id)

    async def edit_message_text(self, **kwargs):
        self.group_messages.append(kwargs)
        return SimpleNamespace(message_id=kwargs["message_id"])

    async def send_photo(self, **kwargs):
        self.private_photos.append(kwargs)
        return SimpleNamespace(message_id=70, photo=[SimpleNamespace(file_id="safe-file-id")])


class Query:
    def __init__(self, data, message):
        self.data, self.message, self.id = data, message, "query-" + data[-8:]
        self.answers = []
    async def answer(self, *args, **kwargs): self.answers.append((args, kwargs))


def group_update(user_id, *, message_id=1, query=None, text=None):
    message = SimpleNamespace(message_id=message_id, is_topic_message=True,
        message_thread_id=12, date=datetime.now(timezone.utc),
        reply_to_message=None, text=text, reply_text=None)
    return SimpleNamespace(effective_chat=SimpleNamespace(id=-100, type="supergroup"),
        effective_user=SimpleNamespace(id=user_id, first_name=f"Oyuncu {user_id}"),
        effective_message=message, callback_query=query)


async def test_human_mode_delivers_only_to_narrator_then_rotates_to_winner():
    repo, bot = Repository(), Bot()
    service = IdentityGameService(repo, cards=load_cards())
    handler = IdentityGameHandler(service)
    context = SimpleNamespace(bot=bot)
    await handler.command(group_update(4), context)
    state = await service.current(chat_id=-100, thread_id=12)
    assert state["phase"] == "setup"
    panel = SimpleNamespace(message_id=state["panel_message_id"], is_topic_message=True,
                            message_thread_id=12)
    query = Query(ui.callback_data(state, "s"), panel)
    await handler.callback(group_update(4, query=query), context)
    state = await service.current(chat_id=-100, thread_id=12)
    assert state["phase"] == "playing"
    assert [photo["chat_id"] for photo in bot.private_photos] == [4]
    card = service.card_for(state, user_id=4)
    public = "\n".join(str(message.get("text", "")) for message in bot.group_messages)
    assert card["name"] not in public
    blocked = Query(ui.callback_data(state, "card"), panel)
    await handler.callback(group_update(5, query=blocked), context)
    assert len(bot.private_photos) == 1
    assert blocked.answers[-1][1]["show_alert"] is True
    await handler.on_text(group_update(5, message_id=88, text=card["name"]),
                          context, card["name"])
    state = await service.current(chat_id=-100, thread_id=12)
    assert state["winner_id"] == 5
    assert state["scores"]["5"] == 6
    await service.act(chat_id=-100, thread_id=12, action_id="clock-next",
        action="clock", now=time.time() + 4)
    state = await service.current(chat_id=-100, thread_id=12)
    await handler.process(bot, {"chat_id": -100, "state": state})
    state = await service.current(chat_id=-100, thread_id=12)
    assert state["narrator_id"] == 5
    assert [photo["chat_id"] for photo in bot.private_photos] == [4, 5]


async def test_first_time_narrator_uses_bound_start_link_to_receive_card():
    class BlockedBot(Bot):
        blocked = True
        async def send_photo(self, **kwargs):
            if self.blocked:
                raise Forbidden("bot cannot initiate conversation")
            return await super().send_photo(**kwargs)
        async def get_me(self):
            return SimpleNamespace(username="ArelChat_Bot")

    service = IdentityGameService(Repository(), cards=load_cards())
    bot, handler = BlockedBot(), IdentityGameHandler(service)
    context = SimpleNamespace(bot=bot)
    await handler.command(group_update(4), context)
    state = await service.current(chat_id=-100, thread_id=12)
    panel = SimpleNamespace(message_id=state["panel_message_id"], is_topic_message=True,
                            message_thread_id=12)
    await handler.callback(group_update(4, query=Query(ui.callback_data(state, "s"), panel)), context)
    state = await service.current(chat_id=-100, thread_id=12)
    assert state["phase"] == "awaiting_card"
    query = Query(ui.callback_data(state, "card"), panel)
    await handler.callback(group_update(4, query=query), context)
    url = query.answers[-1][1]["url"]
    payload = url.split("start=", 1)[1]
    assert await service.resolve_card_invite(payload, user_id=5) is None
    bot.blocked = False
    answers = []
    async def reply_text(text): answers.append(text)
    private = SimpleNamespace(effective_chat=SimpleNamespace(type="private"),
                              effective_user=SimpleNamespace(id=4),
                              effective_message=SimpleNamespace(reply_text=reply_text))
    assert await handler.deep_link(private, context, payload)
    assert [photo["chat_id"] for photo in bot.private_photos] == [4]
    assert (await service.current(chat_id=-100, thread_id=12))["phase"] == "playing"


async def test_narrator_spoiler_voids_round_without_reward():
    service = IdentityGameService(Repository(), cards=load_cards())
    bot, handler = Bot(), IdentityGameHandler(service)
    bot.deleted = []
    async def delete_message(**kwargs): bot.deleted.append(kwargs)
    bot.delete_message = delete_message
    context = SimpleNamespace(bot=bot)
    await handler.command(group_update(4), context)
    state = await service.current(chat_id=-100, thread_id=12)
    panel = SimpleNamespace(message_id=state["panel_message_id"], is_topic_message=True,
                            message_thread_id=12)
    await handler.callback(group_update(4, query=Query(ui.callback_data(state, "s"), panel)), context)
    state = await service.current(chat_id=-100, thread_id=12)
    answer = service.card_for(state, user_id=4)["name"]
    await handler.on_text(group_update(4, message_id=91, text=f"Cevap {answer}"),
                          context, f"Cevap {answer}")
    state = await service.current(chat_id=-100, thread_id=12)
    assert state["phase"] == "waiting_volunteer"
    assert state["scores"] == {}
    assert bot.deleted == [{"chat_id": -100, "message_id": 91}]


async def test_repeated_command_points_to_existing_panel_without_new_game():
    service = IdentityGameService(Repository(), cards=load_cards())
    bot, handler = Bot(), IdentityGameHandler(service)
    context = SimpleNamespace(bot=bot)
    await handler.command(group_update(4), context)
    original = await service.current(chat_id=-100, thread_id=12)
    notices = []
    async def reply_text(text, **kwargs): notices.append((text, kwargs))
    again = group_update(4, message_id=91)
    again.effective_message.reply_text = reply_text
    await handler.command(again, context)
    current = await service.current(chat_id=-100, thread_id=12)
    assert current["session_id"] == original["session_id"]
    assert len([row for row in bot.group_messages if "message_id" not in row]) == 1
    assert notices[0][1]["reply_to_message_id"] == original["panel_message_id"]
