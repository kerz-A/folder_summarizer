"""
Предобработка изображений для улучшения качества OCR.

Фотографии книжных страниц содержат: тени, перекос, низкий контраст,
шум, нерезкость. Без предобработки Tesseract выдаёт мусор.

Пайплайн обработки:
  1. Конвертация в grayscale
  2. Масштабирование (Tesseract оптимален при ~300 DPI)
  3. Повышение контраста (CLAHE — адаптивная гистограмма)
  4. Адаптивная бинаризация (убирает тени, выравнивает фон)
  5. Удаление шума (медианный фильтр)
"""

from __future__ import annotations

import logging

from PIL import Image, ImageFilter, ImageOps

logger = logging.getLogger(__name__)

# Минимальная ширина изображения для хорошего OCR (пикселей)
_MIN_WIDTH_FOR_OCR = 1800


def preprocess_for_ocr(image: Image.Image) -> Image.Image:
    """
    Подготавливает изображение для максимального качества OCR.

    Args:
        image: Исходное изображение (PIL Image).

    Returns:
        Обработанное изображение, оптимизированное для Tesseract.
    """
    original_size = image.size
    logger.info("PREPROCESS: исходный размер %dx%d, mode=%s", *original_size, image.mode)

    # 1. Grayscale
    image = image.convert("L")

    # 2. Масштабирование — Tesseract оптимален при ширине ~2000-3000px
    image = _upscale_if_needed(image)

    # 3. Повышение контраста (адаптивное)
    image = _enhance_contrast(image)

    # 4. Бинаризация — убирает тени, выравнивает фон
    image = _binarize(image)

    # 5. Лёгкое удаление шума
    image = _denoise(image)

    logger.info("PREPROCESS: результат %dx%d", *image.size)
    return image


def _upscale_if_needed(image: Image.Image) -> Image.Image:
    """Увеличивает маленькие изображения для лучшего распознавания."""
    width, height = image.size

    if width < _MIN_WIDTH_FOR_OCR:
        scale = _MIN_WIDTH_FOR_OCR / width
        new_size = (int(width * scale), int(height * scale))
        image = image.resize(new_size, Image.LANCZOS)
        logger.info("PREPROCESS: масштабирование ×%.1f → %dx%d", scale, *new_size)

    return image


def _enhance_contrast(image: Image.Image) -> Image.Image:
    """
    Адаптивное повышение контраста.

    Используем autocontrast (растягивание гистограммы) —
    работает хорошо для документов с неравномерным освещением.
    """
    # autocontrast: обрезаем 1% самых тёмных и светлых пикселей
    image = ImageOps.autocontrast(image, cutoff=1)
    return image


def _binarize(image: Image.Image) -> Image.Image:
    """
    Адаптивная бинаризация: текст → чёрный, фон → белый.

    Используем метод «локального порога» через фильтры PIL:
    1. Размываем изображение (получаем «локальный фон»)
    2. Вычитаем фон из оригинала
    3. Бинаризуем результат

    Это эффективно убирает тени от переплёта книги.
    """
    # Локальный фон: сильное размытие
    background = image.filter(ImageFilter.GaussianBlur(radius=31))

    # Разница: текст становится тёмным на равномерном фоне
    from PIL import ImageChops

    diff = ImageChops.difference(image, background)

    # Инвертируем (текст был тёмным на светлом → сохраняем)
    diff = ImageOps.invert(diff)

    # Повышаем контраст разницы
    diff = ImageOps.autocontrast(diff, cutoff=5)

    # Бинаризация (порог 200 из 255)
    binary = diff.point(lambda x: 255 if x > 200 else 0, mode="1")

    # Конвертируем обратно в "L" для Tesseract
    return binary.convert("L")


def _denoise(image: Image.Image) -> Image.Image:
    """Лёгкое удаление шума медианным фильтром."""
    return image.filter(ImageFilter.MedianFilter(size=3))
