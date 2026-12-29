.PHONY: ci
ci:
	uv run --with pytest pytest -q tests
