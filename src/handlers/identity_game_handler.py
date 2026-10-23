"""Telegram delivery for narrator-only visual Kimim Ben rounds."""
from __future__ import annotations

import asyncio
import logging
import time

from telegram.error import BadRequest, TelegramError

from src.features.identity_catalog import card_path
from src.games import identity_game as rules
from src.services import identity_game_ui as ui
from src.storage.game_scope import forum_thread_id

from .handler_utils import is_admin

logger = logging.getLogger(__name__)


class IdentityGameHandler:
    def __init__(self, service, sudo_manager=None, authorization=None):
        self.service = service
        self.sudo_manager = sudo_manager
        self.authorization = authorization
        self._publish_locks = {}

    def _lock(self, chat_id, thread_id):
        return self._publish_locks.setdefault((int(chat_id), thread_id), asyncio.Lock())

    async def _moderator(self, update, context):
        return await is_admin(update, context, self.sudo_manager,
                              authorization=self.authorization)

    async def publish(self, bot, *, chat_id, thread_id=None):
        async with self._lock(chat_id, thread_id):
            state = await self.service.current(chat_id=chat_id, thread_id=thread_id)
            if not state or not state.get("panel_dirty"):
                return
            kwargs = {"chat_id": int(chat_id), "text": ui.group_text(state, cards=self.service.cards),
                      "parse_mode": "HTML", "reply_markup": ui.group_keyboard(state)}
            message_id = state.get("panel_message_id")
            if message_id:
                try:
                    await bot.edit_message_text(message_id=int(message_id), **kwargs)
                except BadRequest as exc:
                    if "not modified" not in str(exc).lower():
                        if "message to edit not found" in str(exc).lower() or "can't be edited" in str(exc).lower():
                            message_id = None
                        else:
                            raise
            if not message_id:
                sent = await bot.send_message(message_thread_id=thread_id, **kwargs)
                message_id = sent.message_id
            await self.service.annotate(chat_id=chat_id, thread_id=thread_id,
                expected_version=state["version"], panel_message_id=int(message_id),
                panel_dirty=False, panel_retry_at=None)

    async def deliver_card(self, bot, *, chat_id, thread_id=None, user_id):
        state = await self.service.current(chat_id=chat_id, thread_id=thread_id)
        if not state:
            raise ValueError("identity_not_found")
        card = self.service.card_for(state, user_id=user_id)
        if state["phase"] == "awaiting_card":
            claimed = await self.service.claim_card_delivery(
                chat_id=chat_id, thread_id=thread_id, user_id=user_id)
            if claimed is None:
                return None
            state = claimed
        path = card_path(card)
        if not path.is_file():
            raise ValueError("identity_cards_unavailable")
        caption = (f"🔐 Kimim Ben · Tur {state['round_no']}\n"
                   f"Kimlik: {card['name']}\n"
                   "Görseli ve cevabı yalnız sen görüyorsun. İpuçlarını gruba yaz; adı açık etme.")
        try:
            with path.open("rb") as stream:
                sent = await bot.send_photo(chat_id=int(user_id), photo=stream,
                                            caption=caption, protect_content=True)
        except (TelegramError, OSError):
            if state["phase"] == "awaiting_card":
                await self.service.annotate(chat_id=chat_id, thread_id=thread_id,
                    expected_version=state["version"], private_claim_until=0,
                    private_retry_at=time.time() + 15)
            raise
        if state["phase"] == "awaiting_card":
            await self.service.act(chat_id=chat_id, thread_id=thread_id,
                action_id=f"card-delivered:{state['session_id']}:{state['round_no']}",
                action="delivered", user_id=user_id, expected_round=state["round_no"])
        return sent

    async def process(self, bot, row):
        chat_id = int(row["chat_id"])
        state = row["state"]
        thread_id = state.get("thread_id")
        now = time.time()
        try:
            await self.service.act(chat_id=chat_id, thread_id=thread_id,
                action_id=f"clock:{state['session_id']}:{state['round_no']}:{state['phase']}:{int(now)}",
                action="clock", now=now)
        except ValueError:
            pass
        state = await self.service.current(chat_id=chat_id, thread_id=thread_id)
        if not state:
            return
        for index in rules.due_clues(state, now=now):
            try:
                await self.service.act(chat_id=chat_id, thread_id=thread_id,
                    action_id=f"clue:{state['session_id']}:{state['round_no']}:{index}",
                    action="clue_sent", value=index, expected_round=state["round_no"], now=now)
            except ValueError:
                break
        state = await self.service.current(chat_id=chat_id, thread_id=thread_id)
        if (state and state["phase"] == "awaiting_card" and
                float(state.get("private_retry_at") or 0) <= now):
            try:
                await self.deliver_card(bot, chat_id=chat_id, thread_id=thread_id,
                                        user_id=state["narrator_id"])
            except (TelegramError, ValueError, OSError) as exc:
                logger.info("Kimim Ben private delivery deferred: %s", type(exc).__name__)
                await self.service.annotate(chat_id=chat_id, thread_id=thread_id,
                    expected_version=state["version"], private_retry_at=now + 15,
                    private_dirty=True)
        await self.service.settle(chat_id=chat_id, thread_id=thread_id)
        await self.publish(bot, chat_id=chat_id, thread_id=thread_id)

    async def command(self, update, context, game_key=None):
        chat, user, message = update.effective_chat, update.effective_user, update.effective_message
        if not chat or chat.type not in {"group", "supergroup"} or not user or not message:
            if message:
                await message.reply_text("Kimim Ben grup içinde oynanır.")
            return True
        thread_id = forum_thread_id(message)
        try:
            status, state = await self.service.open(chat_id=chat.id, thread_id=thread_id,
                                                    owner_id=user.id, owner_name=user.first_name)
            if status == "existing" and state.get("panel_message_id"):
                try:
                    await message.reply_text("Kimim Ben zaten açık; bu panele dön.",
                        reply_to_message_id=int(state["panel_message_id"]))
                except BadRequest:
                    await self.service.annotate(chat_id=chat.id, thread_id=thread_id,
                        expected_version=state["version"], panel_message_id=None,
                        panel_dirty=True)
            state = await self.service.current(chat_id=chat.id, thread_id=thread_id)
            await self.process(context.bot, {"chat_id": chat.id, "state": state})
        except ValueError as exc:
            message_text = ("Bu konuda eski Kimim Ben maçı sürüyor; önce onu bitirin."
                            if str(exc) == "identity_legacy_active" else
                            "Bu konuda başka bir oyun açık; önce o maçı bitirin."
                            if str(exc) == "game_slot_busy" else
                            "Kimim Ben şu anda açılamıyor. Biraz sonra tekrar deneyin.")
            await message.reply_text(message_text)
        return True

    async def callback(self, update, context):
        query = update.callback_query
        if not query or not str(query.data).startswith("kb:"):
            return False
        try:
            session, round_no, code = ui.parse_callback(query.data)
            chat, user, message = update.effective_chat, update.effective_user, query.message
            if not chat or chat.type not in {"group", "supergroup"} or not user or not message:
                raise ValueError("identity_callback_invalid")
            thread_id = forum_thread_id(message)
            state = await self.service.current(chat_id=chat.id, thread_id=thread_id)
            if (not state or state["session_id"] != session or state["round_no"] != round_no or
                    int(state.get("panel_message_id") or 0) != int(message.message_id)):
                raise ValueError("identity_stale_round")
            if code == "h":
                await query.answer(ui.help_text(), show_alert=True)
                return True
            if code == "card":
                if state["narrator_id"] != user.id or state["mode"] != "human":
                    raise ValueError("identity_card_forbidden")
                try:
                    sent = await self.deliver_card(context.bot, chat_id=chat.id,
                        thread_id=thread_id, user_id=user.id)
                    if sent is None:
                        await query.answer("Kart gönderimi sürüyor. Birazdan özel sohbetine bak.")
                        return True
                    await query.answer("Görsel özel sohbetine gönderildi.")
                    await self.process(context.bot, {"chat_id": chat.id, "state": state})
                    return True
                except TelegramError:
                    payload = await self.service.mint_card_invite(
                        chat_id=chat.id, thread_id=thread_id, user_id=user.id)
                    identity = await context.bot.get_me()
                    await query.answer(url=f"https://t.me/{identity.username}?start={payload}")
                    return True
            choices = {"mh": {"mode": "human"}, "mb": {"mode": "bot"},
                       "cp": {"category": "profession"}, "cc": {"category": "celebrity"},
                       "cm": {"category": "mixed"}}
            action = {"s": "start", "v": "volunteer", "n": "next",
                      "p": "pass", "x": "stop"}.get(code, "configure" if code in choices else None)
            if action is None:
                raise ValueError("identity_callback_invalid")
            await self.service.act(chat_id=chat.id, thread_id=thread_id,
                action_id=f"cb:{query.id}", action=action, user_id=user.id,
                user_name=user.first_name, value=choices.get(code),
                expected_round=round_no,
                moderator=await self._moderator(update, context) if action == "stop" else False)
            await query.answer()
            fresh = await self.service.current(chat_id=chat.id, thread_id=thread_id)
            await self.process(context.bot, {"chat_id": chat.id, "state": fresh})
        except ValueError as exc:
            labels = {"identity_card_forbidden": "Bu görsel yalnız anlatıcıya açık.",
                      "identity_stale_round": "Bu düğme eski tura ait. Güncel paneli kullan.",
                      "identity_setup_forbidden": "Modu ve kategoriyi yalnız kurucu seçebilir.",
                      "identity_stop_forbidden": "Oyunu yalnız kurucu veya yönetici bitirebilir."}
            await query.answer(labels.get(str(exc), "İşlem geçerli değil. Güncel paneli kullan."), show_alert=True)
        except Exception as exc:  # noqa: BLE001 - transport boundary, no secret in logs
            logger.warning("Kimim Ben callback deferred: %s", type(exc).__name__)
            await query.answer("İşlem tamamlanamadı. Biraz sonra tekrar dene.", show_alert=True)
        return True

    async def deep_link(self, update, context, payload):
        if not str(payload).startswith("kb_"):
            return False
        if update.effective_chat.type != "private":
            return True
        target = await self.service.resolve_card_invite(payload,
                                                        user_id=update.effective_user.id)
        if target is None:
            await update.effective_message.reply_text("Bu görsel bağlantısı eski veya sana ait değil.")
            return True
        chat_id, thread_id = target
        try:
            sent = await self.deliver_card(context.bot, chat_id=chat_id,
                                    thread_id=thread_id, user_id=update.effective_user.id)
            await update.effective_message.reply_text(
                "Kartın özel sohbetine gönderildi." if sent else "Kart gönderimi sürüyor; birazdan burada görünecek.")
            state = await self.service.current(chat_id=chat_id, thread_id=thread_id)
            await self.process(context.bot, {"chat_id": chat_id, "state": state})
        except (TelegramError, ValueError, OSError):
            await update.effective_message.reply_text("Kart gönderilemedi. Gruptaki güncel düğmeyi tekrar kullan.")
        return True

    async def on_text(self, update, context, text):
        chat, user, message = update.effective_chat, update.effective_user, update.effective_message
        if (not chat or chat.type not in {"group", "supergroup"} or not user or not message or
                not str(text).strip() or str(text).startswith("/")):
            return False
        thread_id = forum_thread_id(message)
        state = await self.service.current(chat_id=chat.id, thread_id=thread_id)
        if not state or state["phase"] != "playing":
            return False
        if getattr(update, "edited_message", None) is message:
            return True
        if (getattr(message, "date", None) and
                message.date.timestamp() < int(state["round_started_at"] or 0)):
            return True
        action = "clue" if state["mode"] == "human" and user.id == state["narrator_id"] else "guess"
        try:
            status, fresh = await self.service.act(chat_id=chat.id, thread_id=thread_id,
                action_id=f"message:{message.message_id}", action=action,
                user_id=user.id, user_name=user.first_name, text=str(text),
                expected_round=state["round_no"])
            if status == "applied" and fresh["phase"] == "result":
                await self.process(context.bot, {"chat_id": chat.id, "state": fresh})
        except ValueError as exc:
            if str(exc) == "identity_clue_spoiler":
                try:
                    await context.bot.delete_message(chat_id=chat.id,
                                                     message_id=message.message_id)
                except (TelegramError, AttributeError):
                    pass
                try:
                    await self.service.act(chat_id=chat.id, thread_id=thread_id,
                        action_id=f"spoiler:{message.message_id}", action="pass",
                        user_id=user.id, expected_round=state["round_no"])
                    fresh = await self.service.current(chat_id=chat.id, thread_id=thread_id)
                    await self.process(context.bot, {"chat_id": chat.id, "state": fresh})
                except ValueError:
                    pass
                try:
                    await context.bot.send_message(chat_id=user.id,
                        text="İpucunda cevap geçtiği için tur puansız kapatıldı. Yeni anlatıcı seçilecek.",
                        protect_content=True)
                except TelegramError:
                    pass
        return True

    async def cancel_for(self, update, context):
        chat, user, message = update.effective_chat, update.effective_user, update.effective_message
        if not chat or chat.type not in {"group", "supergroup"} or not user or not message:
            return False
        thread_id = forum_thread_id(message)
        state = await self.service.current(chat_id=chat.id, thread_id=thread_id)
        if not state or state["phase"] in rules.TERMINAL:
            return False
        try:
            await self.service.act(chat_id=chat.id, thread_id=thread_id,
                action_id=f"cancel:{message.message_id}", action="stop", user_id=user.id,
                moderator=await self._moderator(update, context))
            await self.publish(context.bot, chat_id=chat.id, thread_id=thread_id)
            return True
        except ValueError:
            return False
