"""Compact, secret-safe Telegram panels for Kimim Ben v2."""
from __future__ import annotations

from html import escape

from src.games import identity_game as game
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def callback_data(state: dict, action: str) -> str:
    value = f"kb:{state['session_id']}:{state['round_no']}:{action}"
    if len(value.encode()) > 64:
        raise ValueError("identity_callback_too_long")
    return value


def parse_callback(value: str):
    try:
        prefix, session, round_no, action = str(value).split(":", 3)
        if prefix != "kb" or not session or len(session) != 12 or not action:
            raise ValueError()
        return session, int(round_no), action
    except (ValueError, TypeError):
        raise ValueError("identity_callback_invalid") from None


def _button(state, label, action):
    return InlineKeyboardButton(label, callback_data=callback_data(state, action))


def group_keyboard(state: dict) -> InlineKeyboardMarkup:
    phase = state["phase"]
    rows = []
    if phase == "setup":
        rows.append([_button(state, ("✅ " if state["mode"] == "human" else "") + "🎭 Anlatıcı", "mh"),
                     _button(state, ("✅ " if state["mode"] == "bot" else "") + "🤖 Bot", "mb")])
        rows.append([_button(state, ("✅ " if state["category"] == "profession" else "") + "🛠 Meslekler", "cp"),
                     _button(state, ("✅ " if state["category"] == "celebrity" else "") + "⭐ Ünlüler", "cc"),
                     _button(state, ("✅ " if state["category"] == "mixed" else "") + "🔀 Karışık", "cm")])
        rows.append([_button(state, "▶️ Başlat", "s")])
    elif phase == "awaiting_card":
        rows.append([_button(state, "📸 Görseli al", "card")])
    elif phase == "playing" and state["mode"] == "human":
        rows.append([_button(state, "📸 Görseli al", "card"),
                     _button(state, "⏭ Pas", "p")])
    elif phase == "waiting_volunteer":
        rows.append([_button(state, "🙋 Anlatıcı olmak istiyorum", "v")])
    elif phase == "waiting_next":
        rows.append([_button(state, "➡️ Yeni tur", "n")])
    elif phase in game.TERMINAL:
        rows.append([InlineKeyboardButton("🔄 Yeni oyun", callback_data="game_start_kimim_ben")])
    if phase not in game.TERMINAL:
        rows.append([_button(state, "❔ Nasıl oynanır", "h")])
        if phase == "setup":
            rows.append([_button(state, "✖️ İptal", "x")])
        else:
            rows.append([_button(state, "⏹️ Bitir", "x")])
    return InlineKeyboardMarkup(rows)


def group_text(state: dict, *, cards=()) -> str:
    view = game.public_view(state)
    phase = view["phase"]
    title = "🎭 <b>Kimim Ben?</b>"
    category = {"profession": "Meslekler", "celebrity": "Ünlüler", "mixed": "Karışık"}[view["category"]]
    mode = "Anlatıcı" if view["mode"] == "human" else "Bot"
    lines = [title, f"{mode} modu · {category}"]
    if phase == "setup":
        lines.append("Modu ve kategoriyi seç, ardından başlat. Katılma zorunluluğu yok.")
    elif view["round_no"] > 0:
        lines.append(f"Tur {view['round_no']}")
    if phase == "awaiting_card":
        lines.append("Anlatıcının gizli kartı özel sohbetine gönderiliyor. Süre kart tesliminden sonra başlar.")
    elif phase == "playing":
        if view["mode"] == "human":
            person = escape(view["narrator_name"] or f"Oyuncu {view['narrator_id']}")
            lines.append(f"Anlatıcı: <b>{person}</b> · 100 saniye")
            lines.append("Anlatıcı ipuçlarını yazsın; diğerleri cevabı normal mesajla tahmin etsin.")
        else:
            lines.append("Bot ipuçlarını açıyor · 100 saniye")
            card = next((row for row in cards if row["id"] == state["card_id"]), None)
            if card:
                lines.extend(f"💡 {escape(card['clues'][index])}" for index in view["clues_sent"])
            lines.append("Cevabı normal mesajla yaz.")
    elif phase == "result":
        lines.append(f"✅ {escape(view['winner_name'] or 'Bir oyuncu')} bildi: <b>{escape(view['result_answer'] or '')}</b>")
        lines.append("Sonraki tur hazırlanıyor.")
    elif phase == "waiting_volunteer":
        if view.get("result_answer"):
            lines.append(f"Süre bitti · cevap: <b>{escape(view['result_answer'])}</b>")
        lines.append("Yeni anlatıcı olmak isteyen düğmeye bassın.")
    elif phase == "waiting_next":
        lines.append(f"Süre bitti · cevap: <b>{escape(view['result_answer'] or '')}</b>")
        lines.append("Yeni tur için düğmeye bas.")
    elif phase == "finished":
        lines.append("Kurulum iptal edildi." if view["round_no"] == 0 else "Oyun sona erdi.")
    if view["scores"]:
        ranking = sorted(view["scores"].items(), key=lambda item: (-item[1], int(item[0])))[:5]
        lines.append("🏆 " + " · ".join(
            f"{escape(view['player_names'].get(uid, f'Oyuncu {uid}'))}: {score}"
            for uid, score in ranking))
    return "\n".join(lines)


def help_text() -> str:
    return ("🎭 Anlatıcı modunda gizli görsel yalnız o turun anlatıcısına özelden gider. "
            "Anlatıcı grupta ipucu verir; diğerleri cevabı normal mesajla yazar. "
            "Doğru bilen sonraki anlatıcı olur. 🤖 Bot modunda bot beş dolaylı ipucu verir. "
            "Her tur 100 saniye; ne kadar erken bilirsen o kadar çok puan alırsın.")
