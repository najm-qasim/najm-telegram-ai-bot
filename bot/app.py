"""Entry point: long-polling loop wiring Telegram updates to handlers.

The bot only replies to users. It never posts to the channel; publishing
there remains under Najm's explicit approval outside this bot.
"""
from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

from .ai_client import NvidiaClient
from .config import Config
from .handlers import BotHandlers, looks_like_spam
from .telegram_client import TelegramClient, TelegramError
from .tools_directory import ToolsDirectory
from .usage import UsageStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("najm-telegram-ai-bot")

ROOT = Path(__file__).resolve().parent.parent


def build_handlers(config: Config, telegram: TelegramClient) -> BotHandlers:
    ai = NvidiaClient(
        api_key=config.nvidia_api_key,
        base_url=config.nvidia_base_url,
        text_model=config.text_model,
        vision_model=config.vision_model,
        timeout=config.ai_timeout_seconds,
    )
    directory = ToolsDirectory.load(ROOT / "data" / "tools.json")
    return BotHandlers(
        config=config,
        ai=ai,
        usage=UsageStore(config.database_path),
        directory=directory,
        is_member=lambda user_id: telegram.is_channel_member(
            config.channel_username, user_id
        ),
    )


def process_update(update: dict, telegram: TelegramClient,
                   handlers: BotHandlers) -> None:
    callback = update.get("callback_query")
    if callback:
        user_id = callback["from"]["id"]
        chat_id = callback["message"]["chat"]["id"]
        reply = handlers.handle_callback(user_id, callback.get("data", ""))
        telegram.answer_callback(callback["id"])
        telegram.send_message(chat_id, reply.text, reply.reply_markup)
        return

    message = update.get("message")
    if not message:
        return
    chat = message["chat"]
    chat_id = chat["id"]
    user_id = message.get("from", {}).get("id", chat_id)
    text = message.get("text", "") or ""

    # In groups, only answer commands to avoid noise.
    if chat.get("type") != "private" and not text.startswith("/"):
        return

    if text.startswith("/"):
        reply = handlers.handle_command(user_id, text)
        if reply is None:
            reply_text = "أمر غير معروف. جرّب /help لعرض المساعدة."
            telegram.send_message(chat_id, reply_text)
        else:
            telegram.send_message(chat_id, reply.text, reply.reply_markup)
        return

    photos = message.get("photo") or []
    if photos:
        largest = max(photos, key=lambda p: p.get("file_size", 0))
        if int(largest.get("file_size") or 0) > handlers.config.max_image_bytes:
            limit_mb = handlers.config.max_image_bytes // (1024 * 1024)
            telegram.send_message(
                chat_id, f"🖼 الصورة كبيرة. الحد الأقصى {limit_mb}MB، أرسل نسخة أصغر.")
            return
        telegram.send_chat_action(chat_id)
        try:
            image_bytes, mime = telegram.download_file(
                largest["file_id"], handlers.config.max_image_bytes)
        except TelegramError:
            telegram.send_message(chat_id, "⚠️ تعذّر تحميل الصورة، حاول مرة أخرى.")
            return
        reply = handlers.handle_image(
            user_id, image_bytes, mime, message.get("caption", "") or "")
        telegram.send_message(chat_id, reply.text, reply.reply_markup)
        return

    if text:
        if looks_like_spam(text):
            telegram.send_message(chat_id, "🚫 رسالتك مليئة بالروابط، أرسل سؤالك دون روابط كثيرة.")
            return
        telegram.send_chat_action(chat_id)
        reply = handlers.handle_text(user_id, text)
        telegram.send_message(chat_id, reply.text, reply.reply_markup)
        return

    telegram.send_message(
        chat_id, "أستطيع مساعدتك نصاً أو بصورة. اكتب سؤالك أو أرسل صورة، أو جرّب /help.")


def main() -> int:
    config = Config.from_env()
    missing = config.missing_secrets()
    if missing:
        print(
            "Missing required environment variables: " + ", ".join(missing)
            + "\nCopy .env.example, fill it, and export the variables. "
              "Never commit real secrets.",
            file=sys.stderr,
        )
        return 2
    telegram = TelegramClient(config.telegram_token)
    handlers = build_handlers(config, telegram)
    log.info(
        "Bot starting. text_model=%s vision_model=%s channel=@%s "
        "free_uses=%s daily_limit=%s",
        config.text_model, config.vision_model, config.channel_username,
        config.free_uses_before_gate, config.daily_limit,
    )
    try:
        me = telegram.prepare_polling()
        log.info("Telegram polling ready for @%s", me.get("username", "unknown"))
    except TelegramError as exc:
        log.error("Telegram startup check failed: %s", exc)
    offset: int | None = None
    while True:
        try:
            updates = telegram.get_updates(offset)
        except TelegramError as exc:
            log.warning("getUpdates failed: %s; retrying in 5s", exc)
            time.sleep(5)
            continue
        for update in updates:
            offset = int(update["update_id"]) + 1
            try:
                process_update(update, telegram, handlers)
            except Exception:  # keep the bot alive on a single bad update
                log.exception("Failed to process update %s", update.get("update_id"))


if __name__ == "__main__":
    raise SystemExit(main())
