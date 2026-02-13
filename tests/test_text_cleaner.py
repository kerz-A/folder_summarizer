"""Тесты очистки OCR-артефактов (мягкая коррекция)."""

from __future__ import annotations

from folder_summarizer.text_cleaner import clean_ocr_text, _fix_mixed_word


class TestFixMixedWord:
    """Тесты исправления отдельных слов."""

    def test_latin_lookalike_replaced(self) -> None:
        """Латинские 'c', 'o', 'a' в кириллическом слове → кириллические."""
        result = _fix_mixed_word("cтатья")
        assert "с" in result

    def test_mostly_cyrillic_fixed(self) -> None:
        """Преимущественно кириллическое слово — лечим, не удаляем."""
        result = _fix_mixed_word("граUдостроительное")
        assert "U" not in result
        assert len(result) > 5

    def test_pure_latin_preserved(self) -> None:
        """Чисто латинское слово (PDF, OCR) — не трогаем."""
        assert _fix_mixed_word("PDF") == "PDF"

    def test_pure_cyrillic_preserved(self) -> None:
        """Чисто кириллическое слово — не трогаем."""
        assert _fix_mixed_word("кодекс") == "кодекс"

    def test_mostly_latin_preserved(self) -> None:
        """Полностью латинское слово — не трогаем."""
        assert _fix_mixed_word("USB") == "USB"

    def test_mixed_with_more_cyrillic_fixed(self) -> None:
        """Слово с кириллицей > латиницы — лечим (B→В, удаляем U,S)."""
        result = _fix_mixed_word("USBТест")
        assert "U" not in result
        assert "Тест" in result


class TestCleanOcrText:
    """Тесты полной очистки текста."""

    def test_mixed_word_fixed_not_deleted(self) -> None:
        """Смешанное слово исправляется, а не удаляется."""
        result = clean_ocr_text("градоcтроительная деятельность")
        assert "градостроительная" in result
        assert "деятельность" in result

    def test_real_cyrillic_preserved(self) -> None:
        """Нормальный кириллический текст не трогается."""
        text = "Статья 15 Гражданского кодекса Российской Федерации"
        result = clean_ocr_text(text)
        assert result == text

    def test_english_terms_preserved(self) -> None:
        """Английские термины в русском тексте сохраняются."""
        text = "Документ в формате PDF для OCR"
        result = clean_ocr_text(text)
        assert "PDF" in result
        assert "OCR" in result

    def test_excessive_newlines_normalized(self) -> None:
        """Множественные пустые строки нормализуются."""
        text = "первая строка\n\n\n\n\nвторая строка"
        result = clean_ocr_text(text)
        assert "\n\n\n" not in result
        assert "первая строка" in result
        assert "вторая строка" in result

    def test_empty_input(self) -> None:
        assert clean_ocr_text("") == ""

    def test_repeated_chars_collapsed(self) -> None:
        """Повторяющиеся символы (артефакт) → схлопываются."""
        result = clean_ocr_text("теееееекст")
        assert "еееее" not in result