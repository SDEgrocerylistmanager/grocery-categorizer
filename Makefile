.PHONY: init test openapi run clean

init:
	git config core.hooksPath .githooks

test:
	python -m pytest -v

# Regenerate openapi.yaml after changing the API
openapi:
	python scripts/export_openapi.py

run:
	uvicorn app.main:create_app --factory --port 8003 --reload
