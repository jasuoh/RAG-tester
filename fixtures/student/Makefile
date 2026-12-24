MYPY_FLAGS = --warn-return-any --warn-unused-ignores \
	--ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

install:
	uv sync

run:
	uv run python -m src --help

debug:
	uv run python -m pdb -m src --help

clean:
	rm -rf __pycache__ src/__pycache__ .mypy_cache

lint:
	uv run flake8 .
	uv run mypy . $(MYPY_FLAGS)

.PHONY: install run debug clean lint
