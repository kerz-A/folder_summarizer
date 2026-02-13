"""Тесты конфигурации."""

from __future__ import annotations

import pytest

from folder_summarizer.config import Config


class TestConfig:
    def test_validate_raises_without_key(self) -> None:
        config = Config(openrouter_api_key="")
        with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
            config.validate()

    def test_validate_passes_with_key(self) -> None:
        config = Config(openrouter_api_key="sk-test")
        config.validate()  # не должно бросить исключение

    def test_default_extensions(self) -> None:
        config = Config()
        assert ".pdf" in config.supported_extensions
        assert ".jpg" in config.supported_extensions
        assert ".webp" in config.supported_extensions

    def test_output_path_property(self) -> None:
        config = Config(output_file="my_report.md")
        assert config.output_path.name == "my_report.md"
