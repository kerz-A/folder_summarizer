"""
Утилиты для очистки текста после OCR.

Стратегия: ЛЕЧИТЬ, а не удалять.
- Смешанные кириллица/латиница → заменяем латинские look-alike на кириллические
- Оставшиеся случайные латинские буквы → убираем из кириллического слова
- Полностью нечитаемые фрагменты (< 3 букв после очистки) → [нечитаемо]
"""

from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)

# Таблица замен: латинские буквы, похожие на кириллические (частая ошибка OCR)
_LATIN_TO_CYRILLIC: dict[str, str] = {
    "A": "А", "a": "а",
    "B": "В",
    "C": "С", "c": "с",
    "E": "Е", "e": "е",
    "H": "Н",
    "K": "К",
    "M": "М",
    "O": "О", "o": "о",
    "P": "Р", "p": "р",
    "T": "Т",
    "X": "Х", "x": "х",
    "y": "у",
}


def _fix_mixed_word(word: str) -> str:
    """
    Исправляет слово со смешанной кириллицей/латиницей.

    Стратегия:
    1. Если слово преимущественно кириллическое — заменяем латинские
       look-alike на кириллические, оставшиеся латинские удаляем.
    2. Если слово преимущественно латинское — оставляем как есть
       (может быть английский термин: PDF, OCR и т.д.).
    3. Если после исправления осталось < 2 букв — возвращаем [?].
    """
    letters = [c for c in word if c.isalpha()]
    if not letters:
        return word

    cyrillic_count = sum(1 for c in letters if "\u0400" <= c <= "\u04ff")
    latin_count = sum(1 for c in letters if c.isascii() and c.isalpha())

    # Нет смешения — возвращаем как есть
    if latin_count == 0 or cyrillic_count == 0:
        return word

    # Преимущественно латинское слово — не трогаем
    if latin_count > cyrillic_count:
        return word

    # Преимущественно кириллическое слово — лечим
    fixed_chars: list[str] = []
    for char in word:
        if char in _LATIN_TO_CYRILLIC:
            # Заменяем look-alike
            fixed_chars.append(_LATIN_TO_CYRILLIC[char])
        elif char.isascii() and char.isalpha():
            # Случайная латинская буква без аналога — пропускаем
            continue
        else:
            fixed_chars.append(char)

    fixed = "".join(fixed_chars)

    # Если после лечения слишком короткое — помечаем
    remaining_letters = sum(1 for c in fixed if c.isalpha())
    if remaining_letters < 2:
        return "[?]"

    return fixed


def clean_ocr_text(text: str) -> str:
    """
    Очищает текст после OCR от типичных артефактов.

    Подход — мягкая коррекция:
    - Латинские look-alike в кириллических словах → замена на кириллицу
    - Случайные латинские вставки → удаление (но слово сохраняется)
    - Мусорные строки (без букв) → удаление
    - Нормализация пробелов и переносов

    Args:
        text: Сырой текст из OCR.

    Returns:
        Очищенный текст с максимальным сохранением информации.
    """
    original_len = len(text)

    # 1. Нормализуем пробельные символы (табы, неразрывные пробелы → обычные)
    text = re.sub(r"[^\S\n]+", " ", text)

    # 2. Убираем строки без единой буквы (чистый мусор из спецсимволов)
    text = re.sub(r"^[^\w]*$", "", text, flags=re.MULTILINE)

    # 3. Исправляем смешанные кириллица/латиница слова
    text = re.sub(r"\S+", lambda m: _fix_mixed_word(m.group(0)), text)

    # 4. Убираем последовательности из 4+ одинаковых символов (артефакт)
    text = re.sub(r"(.)\1{3,}", r"\1\1", text)

    # 5. Схлопываем множественные [?] подряд
    text = re.sub(r"(\[\?\]\s*){2,}", "[?] ", text)

    # 6. Нормализуем пустые строки (не более 2 подряд)
    text = re.sub(r"\n{3,}", "\n\n", text)

    # 7. Убираем пробелы в начале/конце строк
    text = "\n".join(line.strip() for line in text.splitlines())

    cleaned_len = len(text.strip())
    if original_len > 0:
        reduction = round((1 - cleaned_len / original_len) * 100, 1)
        logger.info(
            "OCR CLEAN: %d → %d симв. (%.1f%%)",
            original_len, cleaned_len, reduction,
        )

    return text.strip()
