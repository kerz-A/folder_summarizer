"""
Folder Summarizer — AI-агент для суммаризации папки с документами.

Пайплайн: Map-Reduce + Web Enrichment.
Извлекает текст из PDF/изображений, суммаризирует через LLM,
дополняет из официальных источников через веб-поиск.

Quick start::

    from folder_summarizer import Config, Pipeline

    config = Config(openrouter_api_key="sk-or-v1-...")
    pipeline = Pipeline(config)
    summary = pipeline.run("/path/to/docs")
"""

from __future__ import annotations

from folder_summarizer.config import Config
from folder_summarizer.pipeline import ExtractorRegistry, Pipeline

__version__ = "0.1.0"

__all__ = [
    "Config",
    "ExtractorRegistry",
    "Pipeline",
    "__version__",
]
