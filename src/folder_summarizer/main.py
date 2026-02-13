#!/usr/bin/env python3
"""
CLI-интерфейс Folder Summarizer.

Примеры::

    folder-summarizer ./documents
    folder-summarizer ./documents --model "qwen/qwen3-8b:free"
    folder-summarizer ./documents --no-enrich --verbose
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from folder_summarizer.config import Config
from folder_summarizer.enrichers.base import BaseEnricher, EnrichmentResult
from folder_summarizer.pipeline import Pipeline

_EPILOG = """\
Бесплатные модели OpenRouter:
  openrouter/free                      (по умолчанию, авто-роутер)
  deepseek/deepseek-chat-v3-0324:free  (хорошее качество)
  meta-llama/llama-4-scout:free        (большой контекст 512K)
  mistralai/mistral-small-3.1-24b-instruct:free

Переменные окружения:
  OPENROUTER_API_KEY  — API-ключ (обязательно)
  LLM_MODEL           — модель по умолчанию
  OCR_LANGUAGES       — языки Tesseract (по умолчанию rus+eng)
"""


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="folder-summarizer",
        description="AI-саммари по папке с документами",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=_EPILOG,
    )
    parser.add_argument("folder", help="путь к папке с документами")
    parser.add_argument("--api-key", default=None, help="OpenRouter API key")
    parser.add_argument("--model", default=None, help="модель LLM на OpenRouter")
    parser.add_argument("-o", "--output", default="summary_output.md", help="выходной файл")
    parser.add_argument("--no-enrich", action="store_true", help="отключить веб-поиск")
    parser.add_argument("--ocr-lang", default=None, help="языки Tesseract OCR")
    parser.add_argument("-v", "--verbose", action="store_true", help="подробные логи")
    return parser


class _NoOpEnricher(BaseEnricher):
    """Заглушка — не делает веб-поиск."""

    def enrich(self, query: str, max_results: int = 3) -> EnrichmentResult:
        return EnrichmentResult(query=query)


def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s │ %(levelname)-7s │ %(name)s │ %(message)s",
        datefmt="%H:%M:%S",
    )


def main() -> None:
    """Точка входа CLI."""
    args = _build_parser().parse_args()
    _setup_logging(args.verbose)

    # Конфиг (значения из .env подтянутся автоматически)
    config = Config(output_file=args.output)

    if args.api_key:
        config.openrouter_api_key = args.api_key
    if args.model:
        config.llm_model = args.model
    if args.ocr_lang:
        config.ocr_languages = args.ocr_lang

    try:
        config.validate()
    except ValueError as exc:
        print(f"\n❌ {exc}", file=sys.stderr)
        sys.exit(1)

    # Пайплайн
    enricher = _NoOpEnricher() if args.no_enrich else None
    pipeline = Pipeline(config, enricher=enricher)

    try:
        summary = pipeline.run(args.folder)
    except FileNotFoundError as exc:
        print(f"\n❌ {exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n⛔ Прервано пользователем")
        sys.exit(130)

    # Сохранение
    output = Path(args.output)
    output.write_text(summary, encoding="utf-8")

    print(f"💾 Сохранено: {output.resolve()}")
    print(f"\n{'─' * 60}")
    preview_limit = 2000
    print(summary[:preview_limit])
    if len(summary) > preview_limit:
        print(f"\n... (+{len(summary) - preview_limit} симв., см. файл)")


if __name__ == "__main__":
    main()
