"""Bot behaviour: commands, gate, limits, modes. Network-free and testable.

Dependencies (AI client, membership checker, usage store) are injected, so
unit tests run fully offline with fakes.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

from .ai_client import AIError
from .config import Config
from .tools_directory import ToolsDirectory
from .usage import UsageStore

MODE_PREFIXES = [
    ("translate", ("ترجم:", "ترجم ", "translate:")),
    ("summarize", ("لخص:", "لخّص:", "لخص ", "summarize:")),
    ("prompt", ("حسّن البرومبت:", "حسن البرومبت:", "حسّن:", "prompt:")),
    ("code", ("برمج:", "اكتب كود", "code:")),
]

HELP_TEXT = """🤖 أنا بوت نجم الذكي، مساعدك داخل Telegram.

ماذا أستطيع؟
• محادثة وأسئلة عامة وتقنية
• برمجة وشرح أكواد: ابدأ رسالتك بـ «برمج:»
• ترجمة: ابدأ بـ «ترجم:»
• تلخيص: ابدأ بـ «لخص:»
• تحسين برومبتات: ابدأ بـ «حسّن البرومبت:»
• تحليل صور: أرسل صورة مع سؤالك أو دون سؤال وسأشرحها وأحل ما فيها

الأوامر:
/start البدء
/help المساعدة
/tools بحث في دليل أدوات نجم (مثال: /tools فيديو)
/channel قناة نجم على Telegram
/reset مسح ذاكرة المحادثة

الاستخدام مجاني بحد يومي عادل لكل مستخدم، وبعد أول استخدامات مجانية نطلب انضمامك لقناة نجم لدعم المحتوى."""


def detect_mode(text: str) -> tuple[str, str]:
    """Return (mode, cleaned_text) from Arabic/English prefixes."""
    stripped = text.strip()
    lowered = stripped.lower()
    for mode, prefixes in MODE_PREFIXES:
        for prefix in prefixes:
            if lowered.startswith(prefix.lower()):
                cleaned = stripped[len(prefix):].strip(" :")
                return mode, cleaned or stripped
    return "chat", stripped


@dataclass
class Reply:
    text: str
    reply_markup: Optional[dict] = None


@dataclass
class BotHandlers:
    config: Config
    ai: object  # NvidiaClient or a fake with chat()/analyze_image()
    usage: UsageStore
    directory: ToolsDirectory
    is_member: Callable[[int], bool]
    histories: dict = field(default_factory=dict)
    last_request_at: dict = field(default_factory=dict)
    clock: Callable[[], float] = time.monotonic

    # -- keyboards ---------------------------------------------------------
    def _join_keyboard(self) -> dict:
        return {
            "inline_keyboard": [
                [{"text": "📣 انضم لقناة نجم", "url": self.config.channel_url}],
                [{"text": "✅ انضممت، تحقق", "callback_data": "check_join"}],
            ]
        }

    def _start_keyboard(self) -> dict:
        return {
            "inline_keyboard": [
                [
                    {"text": "🛠 أدوات الذكاء الاصطناعي", "callback_data": "tools"},
                    {"text": "📣 قناة نجم", "url": self.config.channel_url},
                ],
                [{"text": "❓ المساعدة", "callback_data": "help"}],
            ]
        }

    # -- gate & limits -----------------------------------------------------
    def _gate_reply(self) -> Reply:
        return Reply(
            "🌟 استمتعت باستخداماتك المجانية الأولى. للاستمرار مجاناً انضم إلى قناة نجم "
            f"على Telegram ثم اضغط «انضممت، تحقق»:\n{self.config.channel_url}",
            self._join_keyboard(),
        )

    def _check_access(self, user_id: int) -> Optional[Reply]:
        """None = allowed. Otherwise the reply to send instead."""
        if self.usage.today_count(user_id) >= self.config.daily_limit:
            return Reply(
                f"⏳ وصلت حدك اليومي ({self.config.daily_limit} استخداماً). "
                "عد غداً وسأكون جاهزاً، وتابع جديد الأدوات في قناة نجم:\n"
                f"{self.config.channel_url}"
            )
        total = self.usage.total_uses(user_id)
        if total >= self.config.free_uses_before_gate and not self.is_member(user_id):
            return self._gate_reply()
        now = self.clock()
        last = self.last_request_at.get(user_id, 0.0)
        if now - last < self.config.cooldown_seconds:
            return Reply("⏱ لحظة من فضلك، أرسل طلبك بعد ثوانٍ قليلة.")
        return None

    # -- commands ----------------------------------------------------------
    def handle_command(self, user_id: int, text: str) -> Optional[Reply]:
        parts = text.strip().split(maxsplit=1)
        command = parts[0].split("@")[0].lower()
        argument = parts[1].strip() if len(parts) > 1 else ""
        if command == "/start":
            return Reply(
                "أهلاً بك في بوت نجم الذكي 🤖\n"
                "اسألني، أو أرسل صورة لأشرحها وأحل ما فيها، أو اطلب ترجمة وتلخيصاً "
                "وتحسين برومبت وبرمجة.\n"
                f"أول {self.config.free_uses_before_gate} استخدامات مجانية مباشرة، "
                "ثم انضم لقناة نجم للاستمرار مجاناً.",
                self._start_keyboard(),
            )
        if command == "/help":
            return Reply(HELP_TEXT)
        if command == "/channel":
            return Reply(
                f"📣 قناة نجم على Telegram:\n{self.config.channel_url}\n"
                "أدوات ومواقع وبرومبتات مجانية وروابط الفيديوهات أولاً بأول.",
                {"inline_keyboard": [[{"text": "📣 افتح القناة", "url": self.config.channel_url}]]},
            )
        if command == "/tools":
            tools = self.directory.search(argument, limit=5)
            return Reply(self.directory.format_results(tools, self.config.directory_url))
        if command == "/reset":
            self.histories.pop(user_id, None)
            return Reply("🧹 مسحت ذاكرة محادثتنا. ابدأ من جديد متى شئت.")
        if command in ("/translate", "/summarize", "/prompt", "/code"):
            if not argument:
                return Reply("اكتب النص بعد الأمر، مثال: " + command + " النص هنا")
            mode = command[1:]
            return self.handle_text(user_id, argument, forced_mode=mode)
        return None

    def handle_callback(self, user_id: int, data: str) -> Reply:
        if data == "check_join":
            if self.is_member(user_id):
                return Reply("✅ أهلاً بك في قناة نجم! يمكنك الآن الاستمرار مجاناً، اسألني ما تريد.")
            return Reply(
                "لم يظهر انضمامك بعد. انضم أولاً ثم اضغط «انضممت، تحقق» مرة أخرى.",
                self._join_keyboard(),
            )
        if data == "tools":
            return Reply(self.directory.format_results(
                self.directory.search("", limit=5), self.config.directory_url))
        if data == "help":
            return Reply(HELP_TEXT)
        return Reply("اختر من الأزرار أو اكتب سؤالك مباشرة.")

    # -- AI flows ----------------------------------------------------------
    def handle_text(self, user_id: int, text: str,
                    forced_mode: Optional[str] = None) -> Reply:
        text = (text or "").strip()
        if not text:
            return Reply("اكتب سؤالك أو أرسل صورة وسأساعدك.")
        if len(text) > self.config.max_text_chars:
            return Reply(
                f"✂️ رسالتك طويلة ({len(text)} حرفاً). الحد الأقصى "
                f"{self.config.max_text_chars} حرفاً؛ قسّمها أو اختصرها."
            )
        blocked = self._check_access(user_id)
        if blocked:
            return blocked
        mode, cleaned = (forced_mode, text) if forced_mode else detect_mode(text)
        history = self.histories.get(user_id, [])
        self.last_request_at[user_id] = self.clock()
        try:
            answer = self.ai.chat(history, cleaned, mode=mode)
        except AIError as exc:
            return Reply(f"⚠️ {exc}")
        self.usage.record_use(user_id)
        history = history + [
            {"role": "user", "content": cleaned},
            {"role": "assistant", "content": answer},
        ]
        self.histories[user_id] = history[-self.config.max_history_messages:]
        return Reply(answer)

    def handle_image(self, user_id: int, image_bytes: bytes,
                     mime_type: str, caption: str = "") -> Reply:
        if len(image_bytes) > self.config.max_image_bytes:
            limit_mb = self.config.max_image_bytes // (1024 * 1024)
            return Reply(f"🖼 الصورة كبيرة. الحد الأقصى {limit_mb}MB، أرسل نسخة أصغر.")
        if not mime_type.startswith("image/"):
            return Reply("أستطيع تحليل الصور فقط حالياً، أرسل صورة من فضلك.")
        if len(caption or "") > self.config.max_text_chars:
            return Reply("✂️ وصف الصورة طويل جداً، اختصره من فضلك.")
        blocked = self._check_access(user_id)
        if blocked:
            return blocked
        self.last_request_at[user_id] = self.clock()
        try:
            answer = self.ai.analyze_image(image_bytes, mime_type, caption or "")
        except AIError as exc:
            return Reply(f"⚠️ {exc}")
        self.usage.record_use(user_id)
        return Reply(answer)


_SPAM_LINK_RE = re.compile(r"(https?://|t\.me/)\S+", re.IGNORECASE)


def looks_like_spam(text: str) -> bool:
    """Very light abuse guard: messages stuffed with links."""
    return len(_SPAM_LINK_RE.findall(text or "")) >= 4
