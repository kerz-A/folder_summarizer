"""Модуль извлечения текста из файлов различных форматов."""

from __future__ import annotations

from folder_summarizer.extractors.base import BaseExtractor, ExtractionResult
from folder_summarizer.extractors.image_extractor import ImageExtractor
from folder_summarizer.extractors.pdf_extractor import PDFExtractor

__all__ = [
    "BaseExtractor",
    "ExtractionResult",
    "ImageExtractor",
    "PDFExtractor",
]
