"""Конфигурация приложения — единый источник всех настроек."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Загружаем .env один раз при импорте модуля
load_dotenv()


@dataclass(frozen=False)
class Config:
    """
    Главный конфиг приложения.

    Значения читаются из переменных окружения / ``.env`` файла,
    но могут быть переопределены при создании экземпляра::

        config = Config(openrouter_api_key="sk-...", llm_model="qwen/qwen3-8b:free")
    """

    # ── OpenRouter API ──────────────────────────────────────────────
    openrouter_api_key: str = field(
        default_factory=lambda: os.getenv("OPENROUTER_API_KEY", "")
    )
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    # Бесплатные модели: google/gemma-3-1b-it:free, meta-llama/llama-4-scout:free,
    #                    qwen/qwen3-8b:free, deepseek/deepseek-r1-0528:free
    llm_model: str = field(
        default_factory=lambda: os.getenv("LLM_MODEL", "google/gemma-3-1b-it:free")
    )

    # ── OCR ──────────────────────────────────────────────────────────
    ocr_languages: str = field(
        default_factory=lambda: os.getenv("OCR_LANGUAGES", "rus+eng")
    )

    # ── Пайплайн ─────────────────────────────────────────────────────
    supported_extensions: tuple[str, ...] = (
        ".pdf", ".png", ".jpg", ".jpeg", ".webp",
        ".tiff", ".tif", ".bmp",
    )
    max_doc_chunk_size: int = 12_000
    web_search_max_results: int = 3

    # ── Вывод ────────────────────────────────────────────────────────
    output_file: str = "summary_output.md"

    def validate(self) -> None:
        """Проверяет обязательные настройки перед запуском."""
        if not self.openrouter_api_key:
            msg = (
                "Не задан OPENROUTER_API_KEY.\n"
                "  → Создайте файл .env (см. .env.example)\n"
                "  → Или: export OPENROUTER_API_KEY='sk-or-v1-...'"
            )
            raise ValueError(msg)

    @property
    def output_path(self) -> Path:
        return Path(self.output_file)
