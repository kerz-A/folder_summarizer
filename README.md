# 📁 Folder Summarizer

> AI-агент для генерации общего саммари по содержимому папки с документами.
> Поддерживает PDF, сканы, фотографии. Дополняет из официальных источников через веб-поиск.

![Python](https://img.shields.io/badge/python-3.11+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![CI](https://github.com/yourname/folder-summarizer/actions/workflows/ci.yml/badge.svg)

---

## Как это работает

```
Pipeline: Map-Reduce + Web Enrichment

  Файл 1 ──→ Extract ──→ Summary ──┐
  Файл 2 ──→ Extract ──→ Summary ──┤──→ Найти ссылки ──→ Веб-поиск ──→ REDUCE ──→ 📄 Итог
  Файл N ──→ Extract ──→ Summary ──┘      (LLM)         (DuckDuckGo)     (LLM)
```

**5 шагов пайплайна:**

1. **Collect** — рекурсивный сбор файлов (PDF, JPG, WebP, PNG, TIFF, BMP)
2. **Extract** — извлечение текста: PyMuPDF для нативных PDF, Tesseract OCR для сканов/фото
3. **Map** — LLM суммаризирует каждый документ отдельно (масштабируется на сотни файлов)
4. **Enrich** — LLM находит ссылки на статьи законов → DuckDuckGo ищет актуальные тексты
5. **Reduce** — финальная LLM-генерация общего саммари с учётом найденного контекста

## Быстрый старт

### Требования

- Python 3.11+
- Tesseract OCR
- API-ключ OpenRouter (бесплатно)

### Установка

```bash
# 1. Клонировать репозиторий
git clone https://github.com/yourname/folder-summarizer.git
cd folder-summarizer

# 2. Создать виртуальное окружение и установить
make install
# или вручную:
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

# 3. Установить Tesseract OCR
# Ubuntu/Debian:
sudo apt install tesseract-ocr tesseract-ocr-rus
# macOS:
brew install tesseract tesseract-lang

# 4. Настроить API-ключ
cp .env.example .env
# Отредактируйте .env — вставьте ключ OpenRouter
```

### Получение API-ключа

1. Зарегистрируйтесь на [openrouter.ai](https://openrouter.ai/) (бесплатно)
2. Перейдите в **Keys** → **Create Key**
3. Вставьте ключ в `.env`

### Запуск

```bash
# Базовый
folder-summarizer ./documents

# С другой моделью
folder-summarizer ./documents --model "qwen/qwen3-8b:free"

# Без веб-поиска (только LLM)
folder-summarizer ./documents --no-enrich

# С подробными логами
folder-summarizer ./documents --verbose

# Указать выходной файл
folder-summarizer ./documents -o report.md
```

## Разработка

```bash
# Установить dev-зависимости + pre-commit хуки
make dev

# Запустить линтер
make lint

# Автоформатирование
make format

# Проверка типов
make typecheck

# Тесты
make test

# Тесты с покрытием
make test-cov

# Полная проверка (lint + types + tests)
make test-all
```

## Модульная архитектура

Каждый компонент определён через абстрактный интерфейс (ABC) и может быть заменён:

| Модуль | Интерфейс | Реализация | Можно заменить на |
|---|---|---|---|
| Экстракторы | `BaseExtractor` | `PDFExtractor`, `ImageExtractor` | DOCX, Google Vision OCR |
| Обогатители | `BaseEnricher` | `WebSearchEnricher` | API КонсультантПлюс, Гарант |
| Суммаризаторы | `BaseSummarizer` | `OpenRouterSummarizer` | OpenAI, Ollama, Claude |

### Добавить новый тип файлов

```python
from folder_summarizer.extractors.base import BaseExtractor, ExtractionResult

class DocxExtractor(BaseExtractor):
    @property
    def supported_extensions(self):
        return (".docx",)

    def extract(self, file_path):
        # ваша логика
        return ExtractionResult(...)

# Регистрация в пайплайне:
pipeline.registry.register(DocxExtractor())
```

### Заменить LLM

```python
from folder_summarizer.summarizers.base import BaseSummarizer

class OllamaSummarizer(BaseSummarizer):
    def summarize_document(self, text, file_name): ...
    def summarize_all(self, doc_summaries, enrichment_context=""): ...
    def extract_legal_references(self, text): ...

pipeline = Pipeline(config, summarizer=OllamaSummarizer())
```

### Заменить источник обогащения

```python
from folder_summarizer.enrichers.base import BaseEnricher

class ConsultantPlusEnricher(BaseEnricher):
    def enrich(self, query, max_results=3): ...

pipeline = Pipeline(config, enricher=ConsultantPlusEnricher())
```

## Бесплатные модели OpenRouter

| Модель | Контекст | Примечание |
|---|---|---|
| `google/gemma-3-1b-it:free` | 32K | По умолчанию, быстрая |
| `meta-llama/llama-4-scout:free` | 512K | Огромный контекст |
| `qwen/qwen3-8b:free` | 32K | Хорошее качество |
| `deepseek/deepseek-r1-0528:free` | 64K | Reasoning-модель |

## Структура проекта

```
folder-summarizer/
├── .github/workflows/ci.yml   # GitHub Actions CI
├── .env.example                # Шаблон переменных окружения
├── .gitignore
├── .editorconfig
├── .pre-commit-config.yaml     # Pre-commit хуки
├── LICENSE
├── Makefile                    # Команды разработки
├── README.md
├── pyproject.toml              # Конфигурация проекта (единый файл)
├── src/
│   └── folder_summarizer/
│       ├── __init__.py
│       ├── py.typed            # PEP 561 маркер
│       ├── config.py           # Конфигурация + .env
│       ├── pipeline.py         # Оркестрация Map-Reduce
│       ├── main.py             # CLI точка входа
│       ├── extractors/         # Извлечение текста
│       │   ├── base.py
│       │   ├── pdf_extractor.py
│       │   └── image_extractor.py
│       ├── enrichers/          # Обогащение из внешних источников
│       │   ├── base.py
│       │   └── web_search.py
│       └── summarizers/        # LLM-суммаризация
│           ├── base.py
│           └── openrouter.py
├── tests/                      # Тесты
│   ├── conftest.py
│   ├── test_config.py
│   ├── test_extractors.py
│   └── test_pipeline.py
└── examples/                   # Примеры использования
    ├── usage.py
    └── sample_docs/
```

## Лицензия

[MIT](LICENSE)
