"""Модуль обогащения контента из внешних источников."""

from __future__ import annotations

from folder_summarizer.enrichers.base import BaseEnricher, EnrichmentResult
from folder_summarizer.enrichers.web_search import WebSearchEnricher

__all__ = ["BaseEnricher", "EnrichmentResult", "WebSearchEnricher"]
