"""
Экстрактор текста из изображений через Tesseract OCR.

Включает предобработку изображений:
- Масштабирование, повышение контраста, бинаризация, удаление шума.
- Если стандартная предобработка не помогла — пробуем альтернативную.

Поддерживаемые форматы: JPG, JPEG, PNG, WebP, TIFF, BMP.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytesseract
from PIL import Image, ImageOps

from folder_summarizer.extractors.base import BaseExtractor, ExtractionResult
from folder_summarizer.image_preprocessor import preprocess_for_ocr

logger = logging.getLogger(__name__)

# Tesseract config: PSM 6 = предполагаем единый блок текста
# Хорошо работает для фото страниц книг/документов
_TESSERACT_CONFIG = "--psm 6"

# Минимум символов кириллицы, чтобы считать OCR успешным
_MIN_CYRILLIC_CHARS = 30


def _count_cyrillic(text: str) -> int:
    """Считает количество кириллических букв в тексте."""
    return sum(1 for c in text if "\u0400" <= c <= "\u04ff")


class ImageExtractor(BaseExtractor):
    """
    OCR-экстрактор для изображений с предобработкой.

    Стратегия (3 попытки с возрастающей обработкой):
      1. Полная предобработка (grayscale → масштаб → контраст → бинаризация)
      2. Упрощённая обработка (grayscale → контраст, без бинаризации)
      3. Сырое изображение (без обработки, как раньше)

    Выбирается результат с наибольшим количеством кириллических символов.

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

        # Пробуем несколько стратегий, выбираем лучший результат
        best_text = ""
        best_method = ""
        best_cyrillic = 0

        for strategy_name, strategy_fn in self._strategies(image):
            try:
                processed = strategy_fn()
                text = pytesseract.image_to_string(
                    processed,
                    lang=self._ocr_languages,
                    config=_TESSERACT_CONFIG,
                ).strip()

                cyrillic = _count_cyrillic(text)
                logger.info(
                    "IMG [%s]: %d симв., %d кириллица",
                    strategy_name, len(text), cyrillic,
                )

                if cyrillic > best_cyrillic:
                    best_text = text
                    best_method = strategy_name
                    best_cyrillic = cyrillic

                # Если хороший результат — не пробуем дальше
                if cyrillic >= _MIN_CYRILLIC_CHARS:
                    break

            except Exception:
                logger.warning("IMG [%s]: ошибка обработки", strategy_name)

        if not best_text:
            best_text = "[IMG: не удалось извлечь текст]"
            best_method = "failed"

        logger.info(
            "IMG: %s → %d симв., %d кириллица [%s]",
            file_path.name, len(best_text), best_cyrillic, best_method,
        )

        return ExtractionResult(
            file_path=str(file_path),
            file_name=file_path.name,
            text=best_text,
            page_count=1,
            method=f"tesseract_{best_method}",
        )

    def _strategies(self, image: Image.Image) -> list[tuple[str, callable]]:
        """Список стратегий предобработки (от лучшей к простейшей)."""
        return [
            ("preprocessed", lambda: preprocess_for_ocr(image.copy())),
            ("grayscale_contrast", lambda: self._simple_preprocess(image.copy())),
            ("raw", lambda: self._raw_convert(image.copy())),
        ]

    @staticmethod
    def _simple_preprocess(image: Image.Image) -> Image.Image:
        """Упрощённая обработка: grayscale + контраст (без бинаризации)."""
        gray = image.convert("L")
        enhanced = ImageOps.autocontrast(gray, cutoff=2)
        return enhanced

    @staticmethod
    def _raw_convert(image: Image.Image) -> Image.Image:
        """Минимальная обработка: только конвертация в RGB/L."""
        if image.mode not in ("RGB", "L"):
            return image.convert("RGB")
        return image
