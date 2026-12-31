# NAJM Telegram AI Bot | بوت نجم الذكي على Telegram

A multimodal Arabic AI assistant inside Telegram, built for the audience of
[NAJM | نجم](https://t.me/nagm177ab) — chat, coding, translation,
summarization, prompt improvement, and image analysis, powered by free
[NVIDIA NIM](https://build.nvidia.com/models) endpoints through an
OpenAI-compatible API.

بوت ذكاء اصطناعي عربي متعدد القدرات داخل Telegram لجمهور قناة
[نجم](https://t.me/nagm177ab): محادثة وأسئلة وبرمجة وترجمة وتلخيص وتحسين
برومبتات وتحليل صور وشرحها وحل ما فيها، بموديلات NVIDIA NIM المجانية عبر
واجهة متوافقة مع OpenAI.

## Features | المزايا

- 💬 **Chat & Q&A** with short conversation memory (`/reset` to clear it)
- 🖼 **Image analysis** — send a photo with or without a question; the bot
  explains it and solves questions/problems visible in it
- 💻 **Coding** (`برمج:` prefix or `/code`), 🌐 **translation** (`ترجم:`),
  📝 **summarization** (`لخص:`), ✨ **prompt improvement** (`حسّن البرومبت:`)
- 🛠 **Tools directory search** — `/tools فيديو` searches Najm's verified
  29-tool Arabic AI directory locally and links the live directory
- 📣 **Channel join gate** — first uses are free for everyone; continuing
  requires joining the NAJM Telegram channel (configurable)
- 🛡 **Fair-use protection** — per-user daily limit, cooldown, message and
  image size caps, link-spam guard, prompt-injection resistant system prompt
- 🔐 **Secrets only from environment variables** — nothing sensitive in code
- 🐍 **Python standard library only** — zero third-party dependencies, runs
  anywhere Python 3.10+ runs, including free hosting tiers

> The bot only replies to users. It never posts to the channel; publishing
> there stays under the owner's explicit approval.
>
> البوت يرد على المستخدمين فقط ولا ينشر في القناة أبداً؛ النشر يبقى
> باعتماد صاحب القناة الصريح.

## Commands | الأوامر

| Command | Description |
|---|---|
| `/start` | البدء والترحيب |
| `/help` | المساعدة وكل القدرات |
| `/tools [بحث]` | بحث في دليل أدوات نجم (29 أداة ونموذجاً) |
| `/channel` | رابط قناة نجم |
| `/reset` | مسح ذاكرة المحادثة |
| `/translate` `/summarize` `/prompt` `/code` | أوضاع مباشرة مع النص بعد الأمر |

## Quick start | التشغيل

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy its token.
   أنشئ بوتاً من BotFather وانسخ رمزه.
2. Get a free NVIDIA API key at [build.nvidia.com](https://build.nvidia.com).
   احصل على مفتاح NVIDIA مجاني من build.nvidia.com.
3. Add the bot as an **admin of your channel** so it can verify join-gate
   membership (`getChatMember`). أضف البوت مشرفاً على قناتك ليتحقق من الانضمام.
4. Configure and run:

```bash
cp .env.example .env   # fill TELEGRAM_BOT_TOKEN and NVIDIA_API_KEY
export $(grep -v '^#' .env | xargs)
python3 main.py
```

Or with Docker:

```bash
docker build -t najm-telegram-ai-bot .
docker run --env-file .env najm-telegram-ai-bot
```

## Configuration | الإعدادات

All settings are environment variables — see [`.env.example`](.env.example).
Key ones: `NVIDIA_TEXT_MODEL`, `NVIDIA_VISION_MODEL` (swap models freely),
`FREE_USES_BEFORE_GATE`, `DAILY_LIMIT`, `MAX_TEXT_CHARS`, `MAX_IMAGE_BYTES`,
`CHANNEL_USERNAME`.

كل الإعدادات متغيرات بيئة كما في `.env.example`، ومنها الموديل النصي
والبصري وعدد الاستخدامات المجانية قبل بوابة الانضمام والحد اليومي.

## Tests | الاختبارات

Offline unit tests (gate, limits, modes, image flow, tools search, usage):

```bash
python3 -m unittest discover -s tests -v
```

## Project structure | بنية المشروع

```
bot/
  app.py              # long-polling loop, update routing
  handlers.py         # commands, join gate, limits, modes (testable logic)
  ai_client.py        # NVIDIA NIM chat + vision client
  telegram_client.py  # minimal Bot API client (no channel posting)
  tools_directory.py  # local 29-tool directory search
  usage.py            # SQLite daily/total usage tracking
  config.py           # environment-only configuration
data/tools.json       # verified copy of Najm's AI tools directory
tests/test_bot.py     # offline unit tests
```

## Notes & limits | ملاحظات وحدود

- Free NVIDIA endpoints are for development/testing with rate limits that
  can change; the daily per-user cap protects the shared quota.
- Membership checks need the bot to be a channel admin.
- Usage data is stored locally in SQLite (`DATABASE_PATH`); conversation
  memory is in-process and resets on restart.

## Author | المؤلف

**Najm Hanish | نجم حنيش** — IT Engineer, Software Developer & Tech Content
Creator. Telegram: [t.me/nagm177ab](https://t.me/nagm177ab) ·
AI tools directory: https://najm-qasim.github.io/najm-ai-tools-directory/
