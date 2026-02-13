"""
Экстрактор текста из PDF-файлов.

Стратегия:
    1. Извлечь встроенный текст через PyMuPDF (быстро, точно).
    2. Если текста мало — PDF является сканом → предобработка + OCR.
"""

from __future__ import annotations

import logging
from pathlib import Path

import fitz  # PyMuPDF
import pytesseract
from PIL import Image

from folder_summarizer.extractors.base import BaseExtractor, ExtractionResult
from folder_summarizer.image_preprocessor import preprocess_for_ocr

logger = logging.getLogger(__name__)

# Минимум символов, чтобы считать PDF текстовым (не сканом)
_MIN_NATIVE_TEXT_LENGTH = 50

_TESSERACT_CONFIG = "--psm 6"


class PDFExtractor(BaseExtractor):
    """
    Извлекает текст из PDF — нативный текст или предобработка + OCR для сканов.

    Args:
        ocr_languages: Языки Tesseract (по умолчанию ``rus+eng``).
        ocr_dpi: Разрешение рендеринга для OCR (по умолчанию 300).
    """

    def __init__(self, ocr_languages: str = "rus+eng", ocr_dpi: int = 300):
        self._ocr_languages = ocr_languages
        self._ocr_dpi = ocr_dpi

    @property
    def supported_extensions(self) -> tuple[str, ...]:
        return (".pdf",)

    def extract(self, file_path: Path) -> ExtractionResult:
        logger.info("PDF: обработка %s", file_path.name)

        doc = fitz.open(str(file_path))
        page_count = len(doc)

        try:
            text = self._try_native(doc)
            method = "pymupdf_native"

            if len(text) < _MIN_NATIVE_TEXT_LENGTH:
                logger.info("PDF: мало нативного текста → предобработка + OCR (%d стр.)", page_count)
                text = self._try_ocr(doc)
                method = "pymupdf_ocr"
        finally:
            doc.close()

        if not text.strip():
            text = "[PDF: не удалось извлечь текст]"

        logger.info("PDF: %s → %d симв. [%s]", file_path.name, len(text), method)

        return ExtractionResult(
            file_path=str(file_path),
            file_name=file_path.name,
            text=text,
            page_count=page_count,
            method=method,
        )

    def _try_native(self, doc: fitz.Document) -> str:
        """Попытка извлечь встроенный текстовый слой."""
        pages = [page.get_text("text") for page in doc]
        return "\n\n".join(pages).strip()

    def _try_ocr(self, doc: fitz.Document) -> str:
        """OCR каждой страницы: рендер → предобработка → Tesseract."""
        parts: list[str] = []

        for idx, page in enumerate(doc):
            pixmap = page.get_pixmap(dpi=self._ocr_dpi)
            image = Image.frombytes("RGB", [pixmap.width, pixmap.height], pixmap.samples)

            # Предобработка для улучшения OCR
            processed = preprocess_for_ocr(image)

            page_text = pytesseract.image_to_string(
                processed,
                lang=self._ocr_languages,
                config=_TESSERACT_CONFIG,
            )

            if page_text.strip():
                parts.append(f"--- Страница {idx + 1} ---\n{page_text}")

        return "\n\n".join(parts).strip()
