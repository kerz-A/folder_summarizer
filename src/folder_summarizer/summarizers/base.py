"""Базовый контракт для LLM-суммаризаторов."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class SummaryResult:
    """
    Результат LLM-суммаризации.

    Attributes:
        summary: Сгенерированный текст саммари.
        model: Название использованной модели.
        tokens_used: Количество использованных токенов (если доступно).
    """

    summary: str
    model: str
    tokens_used: int = 0


class BaseSummarizer(ABC):
    """
    Абстрактный суммаризатор.

    Возможные реализации:

    - ``OpenRouterSummarizer`` — бесплатные модели через OpenRouter
    - ``OpenAISummarizer`` — OpenAI GPT напрямую
    - ``OllamaSummarizer`` — локальные модели через Ollama
    """

    @abstractmethod
    def summarize_document(self, text: str, file_name: str) -> SummaryResult:
        """
        **Map-фаза**: саммари одного документа.

        Args:
            text: Извлечённый текст.
            file_name: Имя файла (для контекста в промпте).
        """

    @abstractmethod
    def summarize_all(
        self,
        doc_summaries: list[str],
        enrichment_context: str = "",
    ) -> SummaryResult:
        """
        **Reduce-фаза**: финальное саммари по всем документам.

        Args:
            doc_summaries: Саммари отдельных документов из map-фазы.
            enrichment_context: Дополнительный контекст из внешних источников.
        """

    @abstractmethod
    def extract_legal_references(self, text: str) -> list[str]:
        """
        Извлекает ссылки на статьи законов из текста.

        Returns:
            Список поисковых запросов, например:
            ``["Статья 15 ГК РФ актуальная редакция", ...]``
        """
