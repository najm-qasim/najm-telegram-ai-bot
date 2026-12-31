"""Offline unit tests: no network, fake AI and membership."""
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.config import Config
from bot.handlers import BotHandlers, detect_mode, looks_like_spam
from bot.telegram_client import split_message
from bot.tools_directory import ToolsDirectory
from bot.usage import UsageStore

ROOT = Path(__file__).resolve().parent.parent


class FakeAI:
    def __init__(self):
        self.calls = []

    def chat(self, history, user_text, mode="chat"):
        self.calls.append(("chat", mode, user_text, len(history)))
        return f"رد ({mode}): {user_text}"

    def analyze_image(self, image_bytes, mime_type, question):
        self.calls.append(("image", mime_type, question, len(image_bytes)))
        return "شرح الصورة وحل ما فيها."


def make_handlers(member=False, **config_overrides):
    config = Config(
        free_uses_before_gate=config_overrides.pop("free_uses_before_gate", 3),
        daily_limit=config_overrides.pop("daily_limit", 20),
        cooldown_seconds=0,
        **config_overrides,
    )
    ai = FakeAI()
    handlers = BotHandlers(
        config=config,
        ai=ai,
        usage=UsageStore(":memory:"),
        directory=ToolsDirectory.load(ROOT / "data" / "tools.json"),
        is_member=lambda user_id: member,
    )
    return handlers, ai


class TestModes(unittest.TestCase):
    def test_detect_modes(self):
        self.assertEqual(detect_mode("ترجم: hello"), ("translate", "hello"))
        self.assertEqual(detect_mode("لخص: نص طويل")[0], "summarize")
        self.assertEqual(detect_mode("حسّن البرومبت: اكتب قصة")[0], "prompt")
        self.assertEqual(detect_mode("برمج: دالة جمع")[0], "code")
        self.assertEqual(detect_mode("ما الذكاء الاصطناعي؟")[0], "chat")


class TestGateAndLimits(unittest.TestCase):
    def test_free_uses_then_gate_for_non_member(self):
        handlers, ai = make_handlers(member=False, free_uses_before_gate=3)
        for i in range(3):
            reply = handlers.handle_text(1, f"سؤال {i}")
            self.assertIn("رد", reply.text)
        reply = handlers.handle_text(1, "سؤال رابع")
        self.assertIn("انضم", reply.text)
        self.assertIn("t.me/nagm177ab", reply.text)
        self.assertEqual(len(ai.calls), 3)  # gate blocks before AI call

    def test_member_passes_gate(self):
        handlers, ai = make_handlers(member=True, free_uses_before_gate=1)
        handlers.handle_text(2, "أول")
        reply = handlers.handle_text(2, "ثانٍ")
        self.assertIn("رد", reply.text)
        self.assertEqual(len(ai.calls), 2)

    def test_daily_limit(self):
        handlers, ai = make_handlers(member=True, daily_limit=2)
        handlers.handle_text(3, "أ")
        handlers.handle_text(3, "ب")
        reply = handlers.handle_text(3, "ج")
        self.assertIn("حدك اليومي", reply.text)
        self.assertEqual(len(ai.calls), 2)

    def test_text_too_long(self):
        handlers, ai = make_handlers(max_text_chars=10)
        reply = handlers.handle_text(4, "س" * 50)
        self.assertIn("طويلة", reply.text)
        self.assertEqual(ai.calls, [])

    def test_callback_check_join(self):
        handlers, _ = make_handlers(member=True)
        self.assertIn("أهلاً", handlers.handle_callback(5, "check_join").text)
        handlers2, _ = make_handlers(member=False)
        self.assertIn("لم يظهر", handlers2.handle_callback(5, "check_join").text)


class TestImage(unittest.TestCase):
    def test_image_flow(self):
        handlers, ai = make_handlers()
        reply = handlers.handle_image(6, b"\xff\xd8fake", "image/jpeg", "ما هذا؟")
        self.assertIn("شرح الصورة", reply.text)
        self.assertEqual(ai.calls[0][0], "image")

    def test_image_too_large_and_wrong_type(self):
        handlers, ai = make_handlers(max_image_bytes=10)
        self.assertIn("كبيرة", handlers.handle_image(7, b"x" * 50, "image/jpeg").text)
        handlers2, _ = make_handlers()
        self.assertIn("الصور فقط",
                      handlers2.handle_image(7, b"data", "application/pdf").text)
        self.assertEqual(ai.calls, [])


class TestCommandsAndTools(unittest.TestCase):
    def test_commands(self):
        handlers, _ = make_handlers()
        self.assertIn("بوت نجم", handlers.handle_command(8, "/start").text)
        self.assertIn("/tools", handlers.handle_command(8, "/help").text)
        self.assertIn("t.me/nagm177ab", handlers.handle_command(8, "/channel").text)
        self.assertIn("مسحت", handlers.handle_command(8, "/reset").text)
        self.assertIsNone(handlers.handle_command(8, "/unknown"))

    def test_tools_search(self):
        directory = ToolsDirectory.load(ROOT / "data" / "tools.json")
        self.assertEqual(len(directory), 29)
        video = directory.search("فيديو")
        self.assertTrue(video)
        self.assertTrue(all(t["category"] == "video" for t in video))
        by_name = directory.search("runway")
        self.assertEqual(by_name[0]["name"], "Runway")
        chat = directory.search("محادثة")
        self.assertTrue(all(t["category"] == "chat" for t in chat))

    def test_tools_command(self):
        handlers, _ = make_handlers()
        reply = handlers.handle_command(9, "/tools فيديو")
        self.assertIn("دليل نجم", reply.text)


class TestUsageAndUtils(unittest.TestCase):
    def test_usage_counts_and_new_day(self):
        store = UsageStore(":memory:")
        today = date(2026, 12, 31)
        self.assertEqual(store.record_use(1, today), (1, 1))
        self.assertEqual(store.record_use(1, today), (2, 2))
        tomorrow = today + timedelta(days=1)
        self.assertEqual(store.today_count(1, tomorrow), 0)
        self.assertEqual(store.total_uses(1), 2)

    def test_split_message(self):
        self.assertEqual(split_message("قصير"), ["قصير"])
        chunks = split_message("سطر\n" * 3000, limit=4000)
        self.assertTrue(all(len(c) <= 4000 for c in chunks))
        self.assertGreater(len(chunks), 1)

    def test_spam_guard(self):
        self.assertTrue(looks_like_spam("a http://x.co http://y.co http://z.co t.me/spam"))
        self.assertFalse(looks_like_spam("ما رأيك في https://example.com ؟"))

    def test_history_trimmed_and_reset(self):
        handlers, _ = make_handlers(member=True, max_history_messages=4)
        for i in range(5):
            handlers.handle_text(10, f"رسالة {i}")
        self.assertLessEqual(len(handlers.histories[10]), 4)
        handlers.handle_command(10, "/reset")
        self.assertNotIn(10, handlers.histories)


if __name__ == "__main__":
    unittest.main()
