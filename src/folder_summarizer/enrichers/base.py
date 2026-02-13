"""Базовый контракт для обогатителей контента."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class EnrichmentResult:
    """
    Результат поиска дополнительной информации.

    Attributes:
        query: Исходный поисковый запрос.
        snippets: Найденные текстовые фрагменты.
        sources: URL-адреса источников.
    """

    query: str
    snippets: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)

    @property
    def combined_text(self) -> str:
        """Объединённый текст всех сниппетов."""
        return "\n".join(self.snippets)

    @property
    def is_empty(self) -> bool:
        return len(self.snippets) == 0


class BaseEnricher(ABC):
    """
    Абстрактный обогатитель контента.

    Возможные реализации:

    - ``WebSearchEnricher`` — поиск через DuckDuckGo (бесплатно)
    - ``ConsultantPlusEnricher`` — API КонсультантПлюс (если есть доступ)
    - ``LocalKnowledgeEnricher`` — поиск по локальной базе знаний
    """

    @abstractmethod
    def enrich(self, query: str, max_results: int = 3) -> EnrichmentResult:
        """
        Ищет дополнительную информацию по запросу.

        Args:
            query: Поисковый запрос (напр. «Статья 15 ГК РФ»).
            max_results: Максимум результатов.

        Returns:
            Результат с найденными сниппетами и источниками.
        """
