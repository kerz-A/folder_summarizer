"""Тесты экстракторов."""

from __future__ import annotations

from pathlib import Path

from folder_summarizer.extractors.base import ExtractionResult
from folder_summarizer.extractors.image_extractor import ImageExtractor
from folder_summarizer.extractors.pdf_extractor import PDFExtractor


class TestExtractionResult:
    def test_is_empty_with_blank_text(self) -> None:
        result = ExtractionResult(file_path="/a.pdf", file_name="a.pdf", text="   ")
        assert result.is_empty is True

    def test_is_empty_with_content(self) -> None:
        result = ExtractionResult(file_path="/a.pdf", file_name="a.pdf", text="hello")
        assert result.is_empty is False


class TestPDFExtractor:
    def test_supported_extensions(self) -> None:
        ext = PDFExtractor()
        assert ext.supported_extensions == (".pdf",)

    def test_can_handle_pdf(self) -> None:
        ext = PDFExtractor()
        assert ext.can_handle(Path("doc.pdf")) is True
        assert ext.can_handle(Path("doc.txt")) is False

    def test_can_handle_case_insensitive(self) -> None:
        ext = PDFExtractor()
        assert ext.can_handle(Path("DOC.PDF")) is True


class TestImageExtractor:
    def test_supported_extensions(self) -> None:
        ext = ImageExtractor()
        assert ".jpg" in ext.supported_extensions
        assert ".webp" in ext.supported_extensions
        assert ".png" in ext.supported_extensions

    def test_can_handle_images(self) -> None:
        ext = ImageExtractor()
        assert ext.can_handle(Path("scan.jpg")) is True
        assert ext.can_handle(Path("photo.webp")) is True
        assert ext.can_handle(Path("data.csv")) is False
