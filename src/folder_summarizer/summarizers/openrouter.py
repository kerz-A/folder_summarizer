"""
Суммаризатор через OpenRouter API.

Использует OpenAI-совместимый SDK, т.к. OpenRouter реализует
тот же интерфейс ``/v1/chat/completions``.
"""

from __future__ import annotations

import json
import logging
import re

from openai import OpenAI

from folder_summarizer.summarizers.base import BaseSummarizer, SummaryResult

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════
# Промпты вынесены в константы — легко менять без изменения логики
# ═══════════════════════════════════════════════════════════════════════

MAP_SYSTEM_PROMPT = (
    "Ты — юридический AI-ассистент. Тебе дан текст, извлечённый из документа "
    "(возможно, через OCR — могут быть опечатки и артефакты).\n\n"
    "Задача: составь структурированное краткое саммари документа на русском языке.\n"
    "Выдели:\n"
    "- Тип документа (закон, кодекс, договор, справка и т.д.)\n"
    "- Основные темы и положения\n"
    "- Упоминаемые статьи законов (если есть) — укажи точные номера\n"
    "- Ключевые определения и нормы\n\n"
    "Будь точен. Если текст нечитаем — так и напиши."
)

MAP_USER_TEMPLATE = "Файл: {file_name}\n\nТекст документа:\n{text}"

REDUCE_SYSTEM_PROMPT = (
    "Ты — юридический AI-ассистент. Тебе даны краткие саммари нескольких документов "
    "из одной папки, а также дополнительный контекст из официальных источников.\n\n"
    "Задача: составь ОБЩЕЕ саммари по всей папке на русском языке.\n\n"
    "Требования:\n"
    "1. Объедини информацию из всех документов в связный текст\n"
    "2. Если есть ссылки на статьи законов — дополни их актуальным содержанием "
    "из предоставленного контекста\n"
    "3. Выдели общую тематику папки\n"
    "4. Укажи, какие документы содержатся в папке\n"
    "5. Перечисли ключевые правовые нормы и положения\n\n"
    "Формат вывода — Markdown."
)

REDUCE_USER_TEMPLATE = (
    "## Саммари отдельных документов:\n\n{doc_summaries}\n\n"
    "## Дополнительный контекст из официальных источников:\n\n{enrichment_context}"
)

EXTRACT_REFS_SYSTEM_PROMPT = (
    "Из приведённого текста извлеки все ссылки на статьи законов, кодексов "
    "и нормативных актов РФ. Верни JSON-массив поисковых запросов для каждой "
    "найденной ссылки. Если ссылок нет — верни пустой массив [].\n\n"
    'Пример: ["Статья 15 ГК РФ актуальная редакция", '
    '"Статья 131 ГК РФ полный текст"]\n\n'
    "Верни ТОЛЬКО JSON, без пояснений."
)

# Фоллбэк-регулярка для извлечения ссылок, если LLM не справилась
_LEGAL_REF_PATTERN = re.compile(r"[Сс]тать[яиеюёй]+\s+\d+[\.\d]*\s+\w+")


class OpenRouterSummarizer(BaseSummarizer):
    """
    Суммаризатор через бесплатные модели OpenRouter.

    Args:
        api_key: API-ключ OpenRouter.
        base_url: Базовый URL (по умолчанию OpenRouter).
        model: Идентификатор модели.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://openrouter.ai/api/v1",
        model: str = "google/gemma-3-1b-it:free",
    ):
        self._model = model
        self._client = OpenAI(api_key=api_key, base_url=base_url)
        logger.info("LLM: инициализация модели %s", model)

    # ── Приватный метод для вызовов LLM ──────────────────────────────

    def _chat(self, system: str, user: str, max_tokens: int = 2048) -> str:
        """Один вызов chat completion."""
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                max_tokens=max_tokens,
                temperature=0.3,
            )
            return (response.choices[0].message.content or "").strip()
        except Exception:
            logger.exception("LLM: ошибка API-вызова")
            return "[Ошибка LLM]"

    # ── Map-фаза ─────────────────────────────────────────────────────

    def summarize_document(self, text: str, file_name: str) -> SummaryResult:
        logger.info("MAP: %s (%d симв.)", file_name, len(text))

        truncated = self._truncate(text, max_chars=12_000)
        user_msg = MAP_USER_TEMPLATE.format(file_name=file_name, text=truncated)
        summary = self._chat(MAP_SYSTEM_PROMPT, user_msg, max_tokens=1024)

        return SummaryResult(summary=summary, model=self._model)

    # ── Reduce-фаза ──────────────────────────────────────────────────

    def summarize_all(
        self,
        doc_summaries: list[str],
        enrichment_context: str = "",
    ) -> SummaryResult:
        logger.info("REDUCE: %d документов + контекст (%d симв.)", len(doc_summaries), len(enrichment_context))

        joined = "\n\n---\n\n".join(doc_summaries)
        user_msg = REDUCE_USER_TEMPLATE.format(
            doc_summaries=joined,
            enrichment_context=enrichment_context or "Не найден",
        )
        summary = self._chat(REDUCE_SYSTEM_PROMPT, user_msg, max_tokens=3000)

        return SummaryResult(summary=summary, model=self._model)

    # ── Извлечение ссылок на законы ──────────────────────────────────

    def extract_legal_references(self, text: str) -> list[str]:
        truncated = self._truncate(text, max_chars=8_000)
        raw = self._chat(EXTRACT_REFS_SYSTEM_PROMPT, truncated, max_tokens=512)

        # Попытка распарсить JSON из ответа LLM
        refs = self._parse_json_refs(raw)
        if refs is not None:
            return refs[:10]

        # Фоллбэк: regex
        logger.info("LLM не вернула JSON → фоллбэк на regex")
        found = _LEGAL_REF_PATTERN.findall(text[:5_000])
        return [f"{ref} актуальная редакция" for ref in found[:10]]

    # ── Утилиты ──────────────────────────────────────────────────────

    @staticmethod
    def _truncate(text: str, max_chars: int) -> str:
        """Обрезает текст с пометкой, если он был сокращён."""
        if len(text) <= max_chars:
            return text
        return text[:max_chars] + "\n\n[...текст обрезан...]"

    @staticmethod
    def _parse_json_refs(raw: str) -> list[str] | None:
        """Пытается извлечь JSON-массив строк из ответа LLM."""
        try:
            match = re.search(r"\[.*]", raw, re.DOTALL)
            if match:
                parsed = json.loads(match.group())
                if isinstance(parsed, list):
                    return [str(item) for item in parsed]
        except (json.JSONDecodeError, ValueError):
            logger.warning("Не удалось распарсить JSON из ответа LLM")
        return None
