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
# Промпты — строго запрещают галлюцинации и выдумывание терминов
# ═══════════════════════════════════════════════════════════════════════

MAP_SYSTEM_PROMPT = (
    "Ты — юридический AI-ассистент-аналитик.\n\n"
    "Тебе дан текст, извлечённый из документа через OCR. "
    "В тексте МОГУТ быть ошибки распознавания, пропущенные буквы, "
    "обрывки слов и символы [?] (нечитаемые фрагменты). Это нормально.\n\n"
    "## ТВОЯ ЗАДАЧА\n"
    "Извлеки МАКСИМУМ полезной информации из текста и составь краткое саммари "
    "на русском языке.\n\n"
    "## ПРАВИЛА\n"
    "1. Извлекай информацию даже из частично повреждённого текста. "
    "Если слово искажено, но смысл понятен из контекста — восстанови его. "
    "Например: «градстроительная» → «градостроительная», «тертория» → «территория».\n"
    "2. Номера статей указывай ТОЛЬКО те, что ЯВНО видны в тексте.\n"
    "3. НЕ выдумывай содержание статей — только номер и краткий контекст.\n"
    "4. НЕ придумывай термины или нормы, которых нет в тексте.\n"
    "5. Если целый блок текста совсем нечитаем — пропусти его.\n"
    "6. Если текст по большей части нечитаем — напиши что удалось извлечь, "
    "и укажи: «Часть текста не распознана OCR».\n\n"
    "## ФОРМАТ ОТВЕТА\n"
    "- **Тип документа**: (определи по содержимому)\n"
    "- **Основные темы**: (что удалось понять)\n"
    "- **Упомянутые статьи**: (только явно видные номера)\n"
    "- **Ключевые положения**: (кратко, по тексту)"
)

MAP_USER_TEMPLATE = "Файл: {file_name}\n\nТекст документа:\n{text}"

REDUCE_SYSTEM_PROMPT = (
    "Ты — юридический AI-ассистент-аналитик.\n\n"
    "Тебе даны:\n"
    "1. Краткие саммари нескольких документов из одной папки.\n"
    "2. Дополнительный контекст из официальных правовых источников (результаты веб-поиска).\n\n"
    "## ТВОЯ ЗАДАЧА\n"
    "Составь ОБЩЕЕ саммари по всей папке на русском языке в формате Markdown.\n\n"
    "## ПРАВИЛА\n"
    "1. Включи информацию из ВСЕХ документов, даже если часть текста была плохо распознана. "
    "Укажи что удалось извлечь, а что нет.\n"
    "2. Дополнительный контекст используй для уточнения содержания "
    "тех статей и норм, которые упомянуты в саммари документов. "
    "Дополнения помечай: «Согласно актуальной редакции: ...»\n"
    "3. НЕ добавляй информацию о статьях или законах, которые НЕ упомянуты в документах.\n"
    "4. НЕ придумывай термины или нормы.\n"
    "5. Если в саммари документа есть пометка о частичной нечитаемости — "
    "включи то, что удалось прочитать, и укажи что часть информации утеряна.\n\n"
    "## СТРУКТУРА ОТВЕТА\n"
    "1. Общая тематика папки\n"
    "2. Перечень документов с кратким описанием (включая частично распознанные)\n"
    "3. Ключевые правовые нормы (из документов + уточнения из контекста)\n"
    "4. Связи между документами"
)

REDUCE_USER_TEMPLATE = (
    "## Саммари отдельных документов:\n\n{doc_summaries}\n\n"
    "## Дополнительный контекст из официальных источников:\n\n{enrichment_context}"
)

EXTRACT_REFS_SYSTEM_PROMPT = (
    "Из приведённого текста извлеки ссылки на статьи законов, кодексов "
    "и нормативных актов РФ.\n\n"
    "ПРАВИЛА:\n"
    "- Извлекай ТОЛЬКО чётко читаемые ссылки вида «Статья 15 ГК РФ», «ст. 13», "
    "«Федеральный закон от ... № ...».\n"
    "- Игнорируй нечитаемые фрагменты и артефакты OCR.\n"
    "- Если ссылка обрезана или искажена — НЕ включай её.\n"
    "- Для каждой найденной ссылки составь поисковый запрос.\n\n"
    "Верни JSON-массив строк. Если чётких ссылок нет — верни [].\n"
    'Пример: ["Статья 15 ГК РФ актуальная редакция", '
    '"Статья 16.1 ГК РФ компенсация ущерба"]\n\n'
    "Верни ТОЛЬКО JSON, без пояснений."
)

# Фоллбэк-регулярка для извлечения ссылок
_LEGAL_REF_PATTERN = re.compile(
    r"(?:[Сс]тать[яиеюёй]+|[Сс]т\.)\s*\d+(?:\.\d+)?\s*"
    r"(?:ГК|ГрК|УК|НК|ТК|КоАП|ЗК|ЖК|СК|АПК|ГПК|УПК|КАС)"
)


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
        model: str = "openrouter/free",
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
                temperature=0.15,  # Низкая температура = меньше выдумок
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
            enrichment_context=enrichment_context or "Дополнительный контекст не найден.",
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

        # Фоллбэк: regex — ищем только чёткие паттерны
        logger.info("LLM не вернула JSON → фоллбэк на regex")
        found = _LEGAL_REF_PATTERN.findall(text[:5_000])
        unique = list(dict.fromkeys(f"{ref.strip()} актуальная редакция" for ref in found))
        return unique[:10]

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
