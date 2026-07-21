
.PHONY: install activate run test clean help

install:
	pip install -r requirements.txt

run:
	python -m src.app

test:
	pytest tests/ -v

clean:
	find . -type d -name __pycache__ -exec rm -r {} +
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache

help:
	@echo "Available commands:"
	@echo "  make install   - Install dependencies"
	@echo "  make run       - Start the Flask server"
	@echo "  make test      - Run tests"
	@echo "  make clean     - Remove cache files"
