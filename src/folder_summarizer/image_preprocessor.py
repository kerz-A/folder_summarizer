"""
Предобработка изображений для улучшения качества OCR.

Оптимальный пайплайн определён эмпирически (debug_ocr.py):
  Лучшая стратегия: Grayscale → Upscale → Autocontrast → Sharpen × 2
  Бинаризация УХУДШАЕТ результат для фото книжных страниц.

Результаты тестов (кириллические символы):
  raw:          1822 / 2055
  upscale+sharp: 2382 / 2247  ← +30% к распознаванию
  бинаризация:   269 / 506   ← УНИЧТОЖАЕТ текст
"""

from __future__ import annotations

import logging

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

logger = logging.getLogger(__name__)

# Минимальная ширина для хорошего OCR (Tesseract оптимален при ~300 DPI)
_MIN_WIDTH_FOR_OCR = 1800


def preprocess_for_ocr(image: Image.Image) -> Image.Image:
    """
    Оптимальная предобработка для OCR фото документов.

    Пайплайн: Grayscale → Upscale → Autocontrast → Double Sharpen.
    Без бинаризации (ухудшает результат на фото книжных страниц).

    Args:
        image: Исходное изображение (PIL Image).

    Returns:
        Обработанное изображение для Tesseract.
    """
    original_size = image.size
    logger.info("PREPROCESS: исходный %dx%d, mode=%s", *original_size, image.mode)

    # 1. Grayscale
    image = image.convert("L")

    # 2. Upscale маленьких изображений
    image = _upscale_if_needed(image)

    # 3. Autocontrast — растягивание гистограммы яркости
    image = ImageOps.autocontrast(image, cutoff=1)

    # 4. Double Sharpen — повышение чёткости текста
    image = image.filter(ImageFilter.SHARPEN)
    image = image.filter(ImageFilter.SHARPEN)

    logger.info("PREPROCESS: результат %dx%d", *image.size)
    return image


def preprocess_simple(image: Image.Image) -> Image.Image:
    """
    Упрощённая предобработка: Grayscale → Autocontrast.

    Используется как фоллбэк, если основная стратегия
    даёт меньше кириллических символов.
    """
    gray = image.convert("L")
    return ImageOps.autocontrast(gray, cutoff=2)


def preprocess_boost(image: Image.Image) -> Image.Image:
    """
    Альтернатива: Upscale → Contrast boost ×2 → Sharpen.

    Хорошо работает для блёклых сканов.
    """
    gray = image.convert("L")
    gray = _upscale_if_needed(gray)
    enhancer = ImageEnhance.Contrast(gray)
    boosted = enhancer.enhance(2.0)
    return boosted.filter(ImageFilter.SHARPEN)


def _upscale_if_needed(image: Image.Image) -> Image.Image:
    """Увеличивает маленькие изображения для Tesseract."""
    width, height = image.size

    if width < _MIN_WIDTH_FOR_OCR:
        scale = _MIN_WIDTH_FOR_OCR / width
        new_size = (int(width * scale), int(height * scale))
        image = image.resize(new_size, Image.LANCZOS)
        logger.info("PREPROCESS: масштабирование ×%.1f → %dx%d", scale, *new_size)

    return image
