"""
Экстрактор текста из изображений через Tesseract OCR.

Стратегия: пробуем ВСЕ варианты предобработки, выбираем лучший
по количеству распознанных кириллических символов.

Эмпирически (debug_ocr.py) лучшая комбинация:
  Upscale → Autocontrast → Double Sharpen + PSM 6
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytesseract
from PIL import Image

from folder_summarizer.extractors.base import BaseExtractor, ExtractionResult
from folder_summarizer.image_preprocessor import (
    preprocess_boost,
    preprocess_for_ocr,
    preprocess_simple,
)

logger = logging.getLogger(__name__)

# PSM 6 = блок текста. Лучший результат для фото страниц документов.
_TESSERACT_CONFIG = "--psm 6"


def _count_cyrillic(text: str) -> int:
    """Считает количество кириллических букв."""
    return sum(1 for c in text if "\u0400" <= c <= "\u04ff")


class ImageExtractor(BaseExtractor):
    """
    OCR-экстрактор для изображений с мульти-стратегией.

    Пробует ВСЕ стратегии предобработки и выбирает результат
    с наибольшим количеством кириллических символов.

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

        # Пробуем ВСЕ стратегии, выбираем лучший результат
        best_text = ""
        best_method = "failed"
        best_cyrillic = 0

        strategies = [
            ("upscale_sharpen", lambda: preprocess_for_ocr(image.copy())),
            ("boost_sharpen", lambda: preprocess_boost(image.copy())),
            ("grayscale_contrast", lambda: preprocess_simple(image.copy())),
            ("raw", lambda: self._raw_convert(image.copy())),
        ]

        for name, prepare_fn in strategies:
            try:
                processed = prepare_fn()
                text = pytesseract.image_to_string(
                    processed,
                    lang=self._ocr_languages,
                    config=_TESSERACT_CONFIG,
                ).strip()

                cyrillic = _count_cyrillic(text)
                logger.info("IMG [%s]: %d симв., %d кириллица", name, len(text), cyrillic)

                if cyrillic > best_cyrillic:
                    best_text = text
                    best_method = name
                    best_cyrillic = cyrillic

            except Exception:
                logger.warning("IMG [%s]: ошибка обработки", name)

        if not best_text:
            best_text = "[IMG: не удалось извлечь текст]"
            best_method = "failed"

        logger.info(
            "IMG: %s → ЛУЧШИЙ [%s]: %d симв., %d кириллица",
            file_path.name, best_method, len(best_text), best_cyrillic,
        )

        return ExtractionResult(
            file_path=str(file_path),
            file_name=file_path.name,
            text=best_text,
            page_count=1,
            method=f"tesseract_{best_method}",
        )

    @staticmethod
    def _raw_convert(image: Image.Image) -> Image.Image:
        """Минимальная обработка: конвертация в RGB/L."""
        if image.mode not in ("RGB", "L"):
            return image.convert("RGB")
        return image
