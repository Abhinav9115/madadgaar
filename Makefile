PYTHON ?= .venv/bin/python
.PHONY: setup dev detect-hardware models ingest build test benchmark verify-offline
setup:
	sh scripts/setup.sh
dev:
	$(PYTHON) run.py
detect-hardware:
	$(PYTHON) -c "from backend.app.local import hardware; print(hardware())"
models:
	$(PYTHON) -m scripts.download_models tiny
ingest:
	$(PYTHON) -m ingestion.pipeline --index data/starter.sqlite
build:
	cd frontend && npm install --ignore-scripts --no-fund --no-audit && npm run build
test:
	$(PYTHON) -m pytest tests -q
	$(PYTHON) -m scripts.ui_test
benchmark:
	$(PYTHON) -m evaluations.evaluate
verify-offline:
	$(PYTHON) -m scripts.verify_offline
