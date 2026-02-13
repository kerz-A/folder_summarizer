"""
Обогатитель через веб-поиск DuckDuckGo.

Бесплатный, не требует API-ключа.
Используется для поиска актуальных текстов статей законов,
нормативных актов и официальных разъяснений.
"""

from __future__ import annotations

import logging

from duckduckgo_search import DDGS

from folder_summarizer.enrichers.base import BaseEnricher, EnrichmentResult

logger = logging.getLogger(__name__)


class WebSearchEnricher(BaseEnricher):
    """
    Поиск дополнительной информации через DuckDuckGo.

    Args:
        region: Регион поиска (по умолчанию ``ru-ru``).
    """

    def __init__(self, region: str = "ru-ru"):
        self._region = region

    def enrich(self, query: str, max_results: int = 3) -> EnrichmentResult:
        logger.info("WEB: поиск %r (max_results=%d)", query, max_results)

        snippets: list[str] = []
        sources: list[str] = []

        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(query, region=self._region, max_results=max_results))

            for result in results:
                title = result.get("title", "")
                body = result.get("body", "")
                href = result.get("href", "")
                snippets.append(f"{title}\n{body}")
                sources.append(href)

            logger.info("WEB: найдено %d результатов для %r", len(snippets), query)

        except Exception:
            logger.exception("WEB: ошибка поиска по запросу %r", query)

        return EnrichmentResult(query=query, snippets=snippets, sources=sources)
