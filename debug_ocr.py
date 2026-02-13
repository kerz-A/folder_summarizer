#!/usr/bin/env python3
"""
Диагностика OCR: сохраняет промежуточные изображения и текст
на каждом этапе предобработки, чтобы понять где теряется информация.

Использование:
    python debug_ocr.py path/to/image.jpg

Создаёт папку debug_output/ с:
    - 1_original.png          — исходное изображение
    - 2_grayscale.png         — после конвертации в grayscale
    - 3_upscaled.png          — после масштабирования
    - 4_contrast.png          — после повышения контраста
    - 5_binarized.png         — после бинаризации
    - 6_denoised.png          — после удаления шума
    - ocr_raw.txt             — OCR без предобработки
    - ocr_grayscale.txt       — OCR после grayscale + контраст
    - ocr_preprocessed.txt    — OCR после полной предобработки
    - ocr_sharpen.txt         — OCR после резкости (альтернатива)
"""

import sys
from pathlib import Path

import pytesseract
from PIL import Image, ImageFilter, ImageOps, ImageChops, ImageEnhance

TESSERACT_CONFIGS = {
    "psm6": "--psm 6",
    "psm3": "--psm 3",
    "psm4": "--psm 4",
}

OCR_LANG = "rus+eng"


def save_and_ocr(image: Image.Image, name: str, output_dir: Path) -> None:
    """Сохраняет изображение и результат OCR для каждого конфига."""
    image.save(output_dir / f"{name}.png")

    for config_name, config in TESSERACT_CONFIGS.items():
        text = pytesseract.image_to_string(image, lang=OCR_LANG, config=config)
        cyrillic = sum(1 for c in text if "\u0400" <= c <= "\u04ff")
        total = len(text.strip())

        txt_path = output_dir / f"{name}_{config_name}.txt"
        txt_path.write_text(text, encoding="utf-8")

        print(f"  {name} [{config_name}]: {total} симв., {cyrillic} кириллица")


def main() -> None:
    if len(sys.argv) < 2:
        print("Использование: python debug_ocr.py <путь_к_изображению>")
        sys.exit(1)

    image_path = Path(sys.argv[1])
    if not image_path.exists():
        print(f"Файл не найден: {image_path}")
        sys.exit(1)

    output_dir = Path("debug_output")
    output_dir.mkdir(exist_ok=True)

    print(f"\n{'='*60}")
    print(f"  Диагностика OCR: {image_path.name}")
    print(f"  Результаты: {output_dir.resolve()}")
    print(f"{'='*60}\n")

    img = Image.open(image_path)
    print(f"Исходное: {img.size[0]}x{img.size[1]}, mode={img.mode}\n")

    # ── 1. Оригинал (конвертация в RGB) ──
    print("── 1. Оригинал (raw RGB) ──")
    raw = img.convert("RGB")
    save_and_ocr(raw, "1_original", output_dir)

    # ── 2. Grayscale ──
    print("\n── 2. Grayscale ──")
    gray = img.convert("L")
    save_and_ocr(gray, "2_grayscale", output_dir)

    # ── 3. Grayscale + autocontrast ──
    print("\n── 3. Grayscale + autocontrast ──")
    contrast = ImageOps.autocontrast(gray, cutoff=1)
    save_and_ocr(contrast, "3_contrast", output_dir)

    # ── 4. Grayscale + upscale (если маленькое) ──
    w, h = gray.size
    if w < 1800:
        scale = 1800 / w
        upscaled = gray.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    else:
        upscaled = gray.copy()
    print(f"\n── 4. Upscaled ({upscaled.size[0]}x{upscaled.size[1]}) ──")
    save_and_ocr(upscaled, "4_upscaled", output_dir)

    # ── 5. Upscaled + autocontrast ──
    print("\n── 5. Upscaled + autocontrast ──")
    up_contrast = ImageOps.autocontrast(upscaled, cutoff=1)
    save_and_ocr(up_contrast, "5_upscaled_contrast", output_dir)

    # ── 6. Sharpen (альтернатива бинаризации) ──
    print("\n── 6. Sharpen (без бинаризации) ──")
    sharpened = up_contrast.filter(ImageFilter.SHARPEN)
    sharpened = sharpened.filter(ImageFilter.SHARPEN)
    save_and_ocr(sharpened, "6_sharpened", output_dir)

    # ── 7. Бинаризация (локальный порог) ──
    print("\n── 7. Бинаризация (локальный порог) ──")
    background = up_contrast.filter(ImageFilter.GaussianBlur(radius=31))
    diff = ImageChops.difference(up_contrast, background)
    diff = ImageOps.invert(diff)
    diff = ImageOps.autocontrast(diff, cutoff=5)
    binary = diff.point(lambda x: 255 if x > 200 else 0, mode="1").convert("L")
    save_and_ocr(binary, "7_binarized", output_dir)

    # ── 8. Простой глобальный порог (альтернатива) ──
    print("\n── 8. Простой порог (threshold=140) ──")
    simple_thresh = up_contrast.point(lambda x: 255 if x > 140 else 0, mode="1").convert("L")
    save_and_ocr(simple_thresh, "8_simple_threshold", output_dir)

    # ── 9. Adaptive: contrast boost + sharpen (без бинаризации) ──
    print("\n── 9. Contrast boost x2 + sharpen ──")
    enhancer = ImageEnhance.Contrast(upscaled)
    boosted = enhancer.enhance(2.0)
    boosted = boosted.filter(ImageFilter.SHARPEN)
    save_and_ocr(boosted, "9_boost_sharpen", output_dir)

    print(f"\n{'='*60}")
    print(f"  Готово! Откройте {output_dir.resolve()}")
    print(f"  Сравните .txt файлы — найдите лучший результат.")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()