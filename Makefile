.PHONY: help install dev lint format test typecheck run clean all

PYTHON   ?= python3
VENV     := .venv
BIN      := $(VENV)/bin
ACTIVATE := . $(BIN)/activate

# Папка по умолчанию для тестового запуска
DOCS_DIR ?= ./examples/sample_docs

# ── Help (default) ───────────────────────────────────────────────────
help: ## Показать все доступные команды
	@echo ""
	@echo "  📁 Folder Summarizer — команды разработки"
	@echo "  ──────────────────────────────────────────"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'
	@echo ""

# ── Environment ──────────────────────────────────────────────────────
venv: ## Создать виртуальное окружение
	$(PYTHON) -m venv $(VENV)
	$(BIN)/pip install --upgrade pip
	@echo "✅ venv создан. Активируйте: source $(VENV)/bin/activate"

install: venv ## Установить проект (production)
	$(BIN)/pip install -e .
	@echo "✅ Проект установлен"

dev: venv ## Установить проект + dev-зависимости
	$(BIN)/pip install -e ".[dev]"
	$(BIN)/pre-commit install
	@echo "✅ Dev-окружение готово"

# ── Code Quality ─────────────────────────────────────────────────────
lint: ## Проверить код линтером (ruff)
	$(BIN)/ruff check src/ tests/

format: ## Автоформатирование кода (ruff)
	$(BIN)/ruff format src/ tests/
	$(BIN)/ruff check --fix src/ tests/

typecheck: ## Проверка типов (mypy)
	$(BIN)/mypy src/folder_summarizer/

# ── Testing ──────────────────────────────────────────────────────────
test: ## Запустить тесты
	$(BIN)/pytest

test-cov: ## Запустить тесты с покрытием
	$(BIN)/pytest --cov=folder_summarizer --cov-report=term-missing

test-all: lint typecheck test ## Полная проверка: lint + types + tests

# ── Run ──────────────────────────────────────────────────────────────
run: ## Запустить на примере: make run DOCS_DIR=./my_docs
	$(BIN)/folder-summarizer $(DOCS_DIR)

run-no-enrich: ## Запустить без веб-поиска
	$(BIN)/folder-summarizer $(DOCS_DIR) --no-enrich

# ── Maintenance ──────────────────────────────────────────────────────
clean: ## Удалить кэши и артефакты сборки
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .ruff_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	rm -rf build/ dist/ htmlcov/ .coverage
	@echo "✅ Очищено"

distclean: clean ## Удалить всё, включая venv
	rm -rf $(VENV)
	@echo "✅ venv удалён"
