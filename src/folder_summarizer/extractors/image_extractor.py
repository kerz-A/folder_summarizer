"""
Экстрактор текста из изображений через Tesseract OCR.

Поддерживаемые форматы: JPG, JPEG, PNG, WebP, TIFF, BMP.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytesseract
from PIL import Image

from folder_summarizer.extractors.base import BaseExtractor, ExtractionResult

logger = logging.getLogger(__name__)


class ImageExtractor(BaseExtractor):
    """
    OCR-экстрактор для изображений.

    Args:
        ocr_languages: Языки Tesseract (по умолчанию ``rus+eng``).
    """

    def __init__(self, ocr_languages: str = "rus+eng"):
        self._ocr_languages = ocr_languages

    @property
    def supported_extensions(self) -> tuple[str, ...]:
        return (".png", ".jpg", ".jpeg", ".webp", ".tiff", ".tif", ".bmp")

    def extract(self, file_path: Path) -> ExtractionResult:
        logger.info("IMG: OCR для %s", file_path.name)

        image = Image.open(file_path)
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")

        text = pytesseract.image_to_string(image, lang=self._ocr_languages).strip()

        if not text:
            text = "[IMG: не удалось извлечь текст]"

        logger.info("IMG: %s → %d симв.", file_path.name, len(text))

        return ExtractionResult(
            file_path=str(file_path),
            file_name=file_path.name,
            text=text,
            page_count=1,
            method="tesseract_ocr",
        )
