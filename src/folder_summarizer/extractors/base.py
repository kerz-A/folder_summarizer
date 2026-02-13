"""Базовый контракт для всех экстракторов текста."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ExtractionResult:
    """
    Результат извлечения текста из одного файла.

    Attributes:
        file_path: Абсолютный путь к файлу.
        file_name: Имя файла (для отображения).
        text: Извлечённый текст.
        page_count: Количество страниц (для PDF).
        method: Название метода извлечения.
    """

    file_path: str
    file_name: str
    text: str
    page_count: int = 1
    method: str = "unknown"

    @property
    def is_empty(self) -> bool:
        """Удалось ли извлечь хоть какой-то текст."""
        return len(self.text.strip()) == 0


class BaseExtractor(ABC):
    """
    Абстрактный экстрактор текста из файлов.

    Для добавления нового формата:

    1. Создайте подкласс ``BaseExtractor``
    2. Реализуйте ``supported_extensions`` и ``extract()``
    3. Зарегистрируйте через ``ExtractorRegistry.register()``

    Example::

        class DocxExtractor(BaseExtractor):
            @property
            def supported_extensions(self) -> tuple[str, ...]:
                return (".docx",)

            def extract(self, file_path: Path) -> ExtractionResult:
                ...
    """

    @property
    @abstractmethod
    def supported_extensions(self) -> tuple[str, ...]:
        """Расширения файлов, которые может обработать экстрактор."""

    @abstractmethod
    def extract(self, file_path: Path) -> ExtractionResult:
        """
        Извлекает текст из файла.

        Args:
            file_path: Путь к файлу.

        Returns:
            Результат с извлечённым текстом.

        Raises:
            FileNotFoundError: Файл не найден.
            RuntimeError: Ошибка при обработке.
        """

    def can_handle(self, file_path: Path) -> bool:
        """Проверяет, поддерживается ли данный файл."""
        return file_path.suffix.lower() in self.supported_extensions
