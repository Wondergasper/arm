.PHONY: help install test lint format clean docker-build docker-up docker-down run dev

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Available targets:'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  %-15s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install dependencies with Poetry
	poetry install

install-dev: ## Install development dependencies
	poetry install --with dev

test: ## Run tests
	poetry run pytest tests/ -v

test-cov: ## Run tests with coverage
	poetry run pytest tests/ --cov=arm --cov-report=html --cov-report=term

lint: ## Run linting
	poetry run ruff check src/
	poetry run mypy src/

format: ## Format code
	poetry run black src/ tests/
	poetry run ruff check --fix src/

clean: ## Clean build artifacts
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info
	rm -rf .pytest_cache/
	rm -rf .coverage
	rm -rf htmlcov/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

docker-build: ## Build Docker image
	docker build -t arm:latest .

docker-up: ## Start services with Docker Compose
	docker-compose up -d

docker-down: ## Stop services
	docker-compose down

docker-logs: ## View Docker logs
	docker-compose logs -f

run: ## Run ARM service locally
	poetry run python -m arm.main

dev: ## Run in development mode with auto-reload
	poetry run uvicorn arm.main:app --reload --host 0.0.0.0 --port 8000

shell: ## Open Python shell with ARM context
	poetry run python

verify-example: ## Test verification endpoint
	curl -X POST http://localhost:8000/verify \
		-H 'Content-Type: application/json' \
		-d '{"query":"Who discovered penicillin?","response":"Alexander Fleming discovered penicillin in 1928.","validation_mode":"standard"}'

health: ## Check service health
	curl http://localhost:8000/health

setup: ## Initial setup
	cp .env.example .env
	@echo "Please edit .env and add your API keys"

quick-start: setup docker-up ## Quick start (setup + run)
	@echo "ARM is starting... Wait 10 seconds then check http://localhost:8000/health"
