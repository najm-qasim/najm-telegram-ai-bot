"""Local, verified copy of Najm's AI tools directory (29 tools).

Search is keyword based over Arabic/English names, descriptions and
categories, with Arabic synonyms for the three categories.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

CATEGORY_AR = {
    "video": "فيديو",
    "avatar": "شخصيات ونصوص",
    "chat": "نماذج محادثة",
}

_SYNONYMS = {
    "فيديو": "video", "مقاطع": "video", "تحريك": "video", "سينمائي": "video",
    "شخصية": "avatar", "شخصيات": "avatar", "نصوص": "avatar", "صوت": "avatar",
    "محادثة": "chat", "شات": "chat", "نموذج": "chat", "نماذج": "chat",
    "برمجة": "chat", "كود": "chat", "كتابة": "chat",
}


def _normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[ً-ٰٟ]", "", text)          # Arabic diacritics
    text = text.replace("ـ", "")                  # tatweel
    text = re.sub(r"[إأآ]", "ا", text)
    text = text.replace("ى", "ي").replace("ة", "ه")
    return text


class ToolsDirectory:
    def __init__(self, tools: list[dict]):
        self.tools = tools

    @classmethod
    def load(cls, path: str | Path) -> "ToolsDirectory":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(data)

    def __len__(self) -> int:
        return len(self.tools)

    def search(self, query: str, limit: int = 5) -> list[dict]:
        query = (query or "").strip()
        if not query:
            return self.tools[:limit]
        tokens = [t for t in re.split(r"\s+", _normalize(query)) if len(t) > 1]
        wanted_categories = {_SYNONYMS[t] for t in tokens if t in _SYNONYMS}
        scored: list[tuple[int, dict]] = []
        for tool in self.tools:
            haystack = _normalize(
                " ".join(
                    str(tool.get(k, ""))
                    for k in ("name", "name_ar", "category", "description_ar")
                )
            )
            score = sum(2 if t in _normalize(tool.get("name", "")) or
                        t in _normalize(tool.get("name_ar", "")) else 1
                        for t in tokens if t in haystack)
            if tool.get("category") in wanted_categories:
                score += 2
            if score:
                scored.append((score, tool))
        scored.sort(key=lambda pair: -pair[0])
        return [tool for _, tool in scored[:limit]]

    def format_results(self, tools: list[dict], directory_url: str) -> str:
        if not tools:
            return (
                "لم أجد أداة مطابقة في الدليل. جرّب كلمة مثل: فيديو، محادثة، شخصيات.\n"
                f"الدليل الكامل ({len(self.tools)} أداة ونموذجاً): {directory_url}"
            )
        lines = ["🛠 من دليل نجم لأدوات الذكاء الاصطناعي:"]
        for tool in tools:
            category = CATEGORY_AR.get(tool.get("category", ""), tool.get("category", ""))
            lines.append(
                f"\n• {tool['name']} ({tool.get('name_ar', '')}) — {category}\n"
                f"  {tool.get('description_ar', '')}\n  {tool.get('url', '')}"
            )
        lines.append(f"\nالدليل الكامل ({len(self.tools)} أداة ونموذجاً): {directory_url}")
        lines.append("تنبيه: الخطط المجانية والمدفوعة تختلف من أداة لأخرى.")
        return "\n".join(lines)
