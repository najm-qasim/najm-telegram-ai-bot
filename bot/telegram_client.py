"""Minimal Telegram Bot API client (long polling), stdlib only.

Deliberately has NO method to post to the channel: publishing there stays
under Najm's explicit approval outside this bot.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

MEMBER_STATUSES = {"member", "administrator", "creator"}


class TelegramError(Exception):
    pass


def split_message(text: str, limit: int = 4000) -> list[str]:
    """Split long replies on paragraph/line boundaries for Telegram."""
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    remaining = text
    while len(remaining) > limit:
        cut = remaining.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = remaining.rfind(" ", 0, limit)
        if cut < limit // 2:
            cut = limit
        chunks.append(remaining[:cut].rstrip())
        remaining = remaining[cut:].lstrip()
    if remaining:
        chunks.append(remaining)
    return chunks


class TelegramClient:
    def __init__(self, token: str, timeout: int = 35):
        self.token = token
        self.timeout = timeout
        self.base = f"https://api.telegram.org/bot{token}"

    def _call(self, method: str, payload: dict | None = None) -> dict:
        request = urllib.request.Request(
            f"{self.base}/{method}",
            data=json.dumps(payload or {}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            description = ""
            try:
                payload = json.loads(exc.read().decode("utf-8"))
                description = str(payload.get("description", ""))
            except Exception:
                pass
            detail = f": {description}" if description else ""
            raise TelegramError(
                f"Telegram {method} HTTP {exc.code}{detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise TelegramError(f"Telegram network error on {method}") from exc
        if not data.get("ok"):
            raise TelegramError(
                f"Telegram {method} failed: {data.get('description', 'unknown')}"
            )
        return data.get("result", {})

    def prepare_polling(self) -> dict:
        """Verify the token and clear any webhook so polling can receive."""
        me = self._call("getMe")
        self._call("deleteWebhook", {"drop_pending_updates": False})
        return me if isinstance(me, dict) else {}

    def get_updates(self, offset: int | None, poll_timeout: int = 25) -> list[dict]:
        payload: dict = {
            "timeout": poll_timeout,
            "allowed_updates": ["message", "callback_query"],
        }
        if offset is not None:
            payload["offset"] = offset
        result = self._call("getUpdates", payload)
        return result if isinstance(result, list) else []

    def send_message(self, chat_id: int, text: str,
                     reply_markup: dict | None = None) -> None:
        chunks = split_message(text)
        for index, chunk in enumerate(chunks):
            payload: dict = {"chat_id": chat_id, "text": chunk}
            if reply_markup and index == len(chunks) - 1:
                payload["reply_markup"] = reply_markup
            self._call("sendMessage", payload)

    def answer_callback(self, callback_id: str, text: str = "") -> None:
        self._call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})

    def send_chat_action(self, chat_id: int, action: str = "typing") -> None:
        try:
            self._call("sendChatAction", {"chat_id": chat_id, "action": action})
        except TelegramError:
            pass  # cosmetic only

    def is_channel_member(self, channel_username: str, user_id: int) -> bool:
        """True if the user joined the channel. The bot must be able to read
        membership: add it as a channel admin (without posting rights needed
        for the check itself, Telegram requires admin to query members)."""
        try:
            member = self._call(
                "getChatMember",
                {"chat_id": f"@{channel_username}", "user_id": user_id},
            )
        except TelegramError:
            return False
        return member.get("status") in MEMBER_STATUSES

    def download_file(self, file_id: str, max_bytes: int) -> tuple[bytes, str]:
        info = self._call("getFile", {"file_id": file_id})
        file_path = info.get("file_path", "")
        size = int(info.get("file_size") or 0)
        if size and size > max_bytes:
            raise TelegramError("file_too_large")
        url = f"https://api.telegram.org/file/bot{self.token}/{file_path}"
        try:
            with urllib.request.urlopen(url, timeout=self.timeout) as response:
                data = response.read(max_bytes + 1)
        except (urllib.error.URLError, TimeoutError) as exc:
            raise TelegramError("download_failed") from exc
        if len(data) > max_bytes:
            raise TelegramError("file_too_large")
        extension = file_path.rsplit(".", 1)[-1].lower() if "." in file_path else "jpg"
        mime = {
            "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
            "webp": "image/webp", "gif": "image/gif",
        }.get(extension, "image/jpeg")
        return data, mime
