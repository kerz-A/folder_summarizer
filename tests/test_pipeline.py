"""Тесты пайплайна."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from folder_summarizer.config import Config
from folder_summarizer.extractors.base import BaseExtractor, ExtractionResult
from folder_summarizer.pipeline import ExtractorRegistry, Pipeline
from tests.conftest import MockEnricher, MockSummarizer


class TestExtractorRegistry:
    def test_register_and_get(self) -> None:
        class FakeExtractor(BaseExtractor):
            @property
            def supported_extensions(self) -> tuple[str, ...]:
                return (".fake",)

            def extract(self, file_path: Path) -> ExtractionResult:
                return ExtractionResult(
                    file_path=str(file_path),
                    file_name=file_path.name,
                    text="fake text",
                )

        registry = ExtractorRegistry()
        registry.register(FakeExtractor())

        assert registry.get_extractor(Path("test.fake")) is not None
        assert registry.get_extractor(Path("test.other")) is None

    def test_chaining(self) -> None:
        class Ext1(BaseExtractor):
            @property
            def supported_extensions(self) -> tuple[str, ...]:
                return (".a",)

            def extract(self, fp: Path) -> ExtractionResult:
                return ExtractionResult(file_path="", file_name="", text="")

        registry = ExtractorRegistry().register(Ext1()).register(Ext1())
        assert len(registry._extractors) == 2


class TestPipeline:
    def test_run_raises_on_missing_folder(self) -> None:
        config = Config(openrouter_api_key="sk-test")
        pipeline = Pipeline(
            config,
            summarizer=MockSummarizer(),
            enricher=MockEnricher(),
        )
        with pytest.raises(FileNotFoundError):
            pipeline.run("/nonexistent/path")

    def test_run_empty_folder(self, tmp_path: Path) -> None:
        config = Config(openrouter_api_key="sk-test")
        pipeline = Pipeline(
            config,
            summarizer=MockSummarizer(),
            enricher=MockEnricher(),
        )
        result = pipeline.run(str(tmp_path))
        assert "не найдено" in result.lower()

    def test_map_summarize_skips_empty(self) -> None:
        config = Config(openrouter_api_key="sk-test")
        pipeline = Pipeline(
            config,
            summarizer=MockSummarizer(),
            enricher=MockEnricher(),
        )
        empty = ExtractionResult(
            file_path="/a.pdf", file_name="a.pdf", text="  "
        )
        summaries = pipeline._map_summarize([empty])
        assert "не извлечён" in summaries[0].lower()
