"""Общие фикстуры для тестов."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from folder_summarizer.config import Config
from folder_summarizer.enrichers.base import BaseEnricher, EnrichmentResult
from folder_summarizer.extractors.base import ExtractionResult
from folder_summarizer.summarizers.base import BaseSummarizer, SummaryResult


# ── Фикстуры ─────────────────────────────────────────────────────────


@pytest.fixture()
def tmp_docs(tmp_path: Path) -> Path:
    """Создаёт временную папку с тестовыми текстовыми файлами."""
    (tmp_path / "test.txt").write_text("Тестовый документ")
    return tmp_path


@pytest.fixture()
def config() -> Config:
    """Конфиг с фейковым ключом для юнит-тестов."""
    return Config(openrouter_api_key="sk-test-fake-key")


# ── Моки компонентов ─────────────────────────────────────────────────


class MockSummarizer(BaseSummarizer):
    """Мок-суммаризатор для тестов без реальных API-вызовов."""

    def summarize_document(self, text: str, file_name: str) -> SummaryResult:
        return SummaryResult(summary=f"Саммари: {file_name}", model="mock")

    def summarize_all(
        self, doc_summaries: list[str], enrichment_context: str = ""
    ) -> SummaryResult:
        return SummaryResult(summary="Общее саммари", model="mock")

    def extract_legal_references(self, text: str) -> list[str]:
        return ["Статья 15 ГК РФ актуальная редакция"]


class MockEnricher(BaseEnricher):
    """Мок-обогатитель для тестов без реального веб-поиска."""

    def enrich(self, query: str, max_results: int = 3) -> EnrichmentResult:
        return EnrichmentResult(
            query=query,
            snippets=[f"Контекст для: {query}"],
            sources=["https://example.com"],
        )


@pytest.fixture()
def mock_summarizer() -> MockSummarizer:
    return MockSummarizer()


@pytest.fixture()
def mock_enricher() -> MockEnricher:
    return MockEnricher()
