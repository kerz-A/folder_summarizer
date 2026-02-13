"""
Пайплайн обработки папки: Map-Reduce + Web Enrichment.

Схема::

    Файлы → Extract → MAP (LLM) → Collect refs → ENRICH (Web) → REDUCE (LLM) → Markdown

Каждый компонент (extractor, enricher, summarizer) подключается
через абстрактный интерфейс и может быть заменён.
"""

from __future__ import annotations

import logging
from pathlib import Path

from folder_summarizer.config import Config
from folder_summarizer.enrichers import BaseEnricher, WebSearchEnricher
from folder_summarizer.extractors import (
    BaseExtractor,
    ExtractionResult,
    ImageExtractor,
    PDFExtractor,
)
from folder_summarizer.summarizers import BaseSummarizer, OpenRouterSummarizer
from folder_summarizer.text_cleaner import clean_ocr_text

logger = logging.getLogger(__name__)


class ExtractorRegistry:
    """
    Реестр экстракторов — маршрутизирует файл к подходящему экстрактору.

    Легко расширяется::

        registry = ExtractorRegistry()
        registry.register(PDFExtractor())
        registry.register(MyDocxExtractor())
    """

    def __init__(self) -> None:
        self._extractors: list[BaseExtractor] = []

    def register(self, extractor: BaseExtractor) -> ExtractorRegistry:
        """Регистрирует новый экстрактор. Возвращает ``self`` для chaining."""
        self._extractors.append(extractor)
        return self

    def get_extractor(self, file_path: Path) -> BaseExtractor | None:
        """Находит подходящий экстрактор для файла или возвращает ``None``."""
        for extractor in self._extractors:
            if extractor.can_handle(file_path):
                return extractor
        return None


class Pipeline:
    """
    Главный пайплайн обработки папки с документами.

    Принимает опциональные компоненты — если не переданы,
    создаёт дефолтные из конфига::

        config = Config(openrouter_api_key="sk-...")
        pipeline = Pipeline(config)
        result = pipeline.run("/path/to/documents")

    Args:
        config: Конфигурация приложения.
        summarizer: LLM-суммаризатор (опционально).
        enricher: Обогатитель контента (опционально).
        registry: Реестр экстракторов (опционально).
    """

    def __init__(
        self,
        config: Config,
        summarizer: BaseSummarizer | None = None,
        enricher: BaseEnricher | None = None,
        registry: ExtractorRegistry | None = None,
    ) -> None:
        self.config = config
        config.validate()

        self.summarizer = summarizer or OpenRouterSummarizer(
            api_key=config.openrouter_api_key,
            base_url=config.openrouter_base_url,
            model=config.llm_model,
        )

        self.enricher: BaseEnricher = enricher or WebSearchEnricher()

        self.registry = registry or self._default_registry(config)

    @staticmethod
    def _default_registry(config: Config) -> ExtractorRegistry:
        """Создаёт реестр с дефолтными экстракторами."""
        return (
            ExtractorRegistry()
            .register(PDFExtractor(ocr_languages=config.ocr_languages))
            .register(ImageExtractor(ocr_languages=config.ocr_languages))
        )

    # ═══════════════════════════════════════════════════════════════════
    # Шаги пайплайна
    # ═══════════════════════════════════════════════════════════════════

    def _collect_files(self, folder: Path) -> list[Path]:
        """Шаг 1: рекурсивный поиск поддерживаемых файлов."""
        files: list[Path] = []
        for ext in self.config.supported_extensions:
            files.extend(folder.rglob(f"*{ext}"))
        files.sort(key=lambda p: p.name)
        logger.info("Найдено %d файлов в %s", len(files), folder)
        return files

    def _extract_all(self, files: list[Path]) -> list[ExtractionResult]:
        """Шаг 2: извлечение текста из всех файлов + очистка OCR-артефактов."""
        results: list[ExtractionResult] = []

        for file_path in files:
            extractor = self.registry.get_extractor(file_path)
            if extractor is None:
                logger.warning("Нет экстрактора для %s — пропуск", file_path.name)
                continue
            try:
                result = extractor.extract(file_path)

                # Очистка OCR-артефактов перед отправкой в LLM
                cleaned_text = clean_ocr_text(result.text)
                result = ExtractionResult(
                    file_path=result.file_path,
                    file_name=result.file_name,
                    text=cleaned_text,
                    page_count=result.page_count,
                    method=result.method,
                )

                results.append(result)
                logger.info("  ✓ %s → %d симв. [%s]", file_path.name, len(result.text), result.method)
            except Exception:
                logger.exception("  ✗ %s → ошибка", file_path.name)

        return results

    def _map_summarize(self, extractions: list[ExtractionResult]) -> list[str]:
        """Шаг 3 (MAP): индивидуальное саммари каждого документа."""
        summaries: list[str] = []

        for extraction in extractions:
            if extraction.is_empty:
                summaries.append(f"**{extraction.file_name}**: текст не извлечён.")
                continue

            result = self.summarizer.summarize_document(extraction.text, extraction.file_name)
            summaries.append(f"### {extraction.file_name}\n\n{result.summary}")

        return summaries

    def _enrich(self, doc_summaries: list[str]) -> str:
        """Шаг 4 (ENRICH): поиск текстов упоминаемых статей законов."""
        combined_text = "\n".join(doc_summaries)
        refs = self.summarizer.extract_legal_references(combined_text)

        if not refs:
            logger.info("ENRICH: ссылок на законы не найдено")
            return ""

        logger.info("ENRICH: %d ссылок → веб-поиск", len(refs))
        parts: list[str] = []

        for ref in refs:
            result = self.enricher.enrich(ref, max_results=self.config.web_search_max_results)
            if not result.is_empty:
                snippets = "\n".join(result.snippets[:2])
                parts.append(f"**{ref}**\n{snippets}")

        return "\n\n---\n\n".join(parts)

    def _reduce(self, doc_summaries: list[str], enrichment: str) -> str:
        """Шаг 5 (REDUCE): финальное объединённое саммари."""
        result = self.summarizer.summarize_all(doc_summaries, enrichment)
        return result.summary

    # ═══════════════════════════════════════════════════════════════════
    # Публичный API
    # ═══════════════════════════════════════════════════════════════════

    def run(self, folder_path: str | Path) -> str:
        """
        Запуск полного пайплайна обработки папки.

        Args:
            folder_path: Путь к папке с документами.

        Returns:
            Итоговое саммари в формате Markdown.

        Raises:
            FileNotFoundError: Папка не существует.
        """
        folder = Path(folder_path)
        if not folder.is_dir():
            msg = f"Папка не найдена: {folder}"
            raise FileNotFoundError(msg)

        self._print_header(folder)

        # Шаг 1
        print("📂 [1/5] Сбор файлов...")
        files = self._collect_files(folder)
        if not files:
            return "В папке не найдено поддерживаемых файлов."

        # Шаг 2
        print(f"📝 [2/5] Извлечение текста из {len(files)} файлов...")
        extractions = self._extract_all(files)

        # Шаг 3
        print("🧠 [3/5] MAP — суммаризация каждого документа...")
        doc_summaries = self._map_summarize(extractions)

        # Шаг 4
        print("🔍 [4/5] ENRICH — поиск контекста в официальных источниках...")
        enrichment = self._enrich(doc_summaries)

        # Шаг 5
        print("📊 [5/5] REDUCE — генерация итогового саммари...")
        final_summary = self._reduce(doc_summaries, enrichment)

        print(f"\n✅ Готово — {len(final_summary)} символов")
        return final_summary

    def _print_header(self, folder: Path) -> None:
        """Красивый заголовок в консоли."""
        width = 60
        print(f"\n{'═' * width}")
        print(f"  📁 Folder Summarizer v0.1.0")
        print(f"  📂 {folder}")
        print(f"  🤖 {self.config.llm_model}")
        print(f"{'═' * width}\n")
