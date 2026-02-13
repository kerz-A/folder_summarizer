#!/usr/bin/env python3
"""
Пример программного использования Folder Summarizer.

Демонстрирует:
  1. Базовый запуск пайплайна
  2. Замену компонентов (кастомный enricher)
  3. Добавление нового экстрактора
"""

from __future__ import annotations

from folder_summarizer import Config, Pipeline
from folder_summarizer.enrichers.base import BaseEnricher, EnrichmentResult


def example_basic() -> None:
    """Базовый запуск — минимальный код."""
    config = Config()  # ключ подтянется из .env
    pipeline = Pipeline(config)
    summary = pipeline.run("./sample_docs")
    print(summary)


def example_custom_enricher() -> None:
    """Замена веб-поиска на свой источник данных."""

    class MyLegalDBEnricher(BaseEnricher):
        """Ищет статьи в локальной базе данных."""

        def enrich(self, query: str, max_results: int = 3) -> EnrichmentResult:
            # Здесь можно подключить свою БД, API КонсультантПлюс и т.д.
            return EnrichmentResult(
                query=query,
                snippets=[f"[Из локальной БД] Контекст для: {query}"],
                sources=["local_db"],
            )

    config = Config()
    pipeline = Pipeline(config, enricher=MyLegalDBEnricher())
    summary = pipeline.run("./sample_docs")
    print(summary)


def example_custom_model() -> None:
    """Использование другой модели."""
    config = Config(llm_model="deepseek/deepseek-r1-0528:free")
    pipeline = Pipeline(config)
    summary = pipeline.run("./sample_docs")
    print(summary)


if __name__ == "__main__":
    example_basic()
