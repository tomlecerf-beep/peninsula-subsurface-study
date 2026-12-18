RUN = uv run --frozen
export PYTHONPATH := src
.PHONY: install lint typecheck schemas test test-offline demo-coverage demo-full verify clean
install:
	uv sync --frozen --all-groups
lint:
	$(RUN) ruff check .
	$(RUN) ruff format --check .
typecheck:
	$(RUN) mypy src
schemas:
	$(RUN) python -m peninsula_study.config
test: test-offline
test-offline:
	$(RUN) pytest --disable-socket --cov=src/peninsula_study --cov-branch --cov-report=term-missing --cov-fail-under=100
demo-coverage demo-full:
	@set -eu; mkdir -p work; dir=$$(mktemp -d work/demo-XXXXXXXX); \
	for script in scripts/0*.py; do $(RUN) python "$$script" --mode $(@:demo-%=%) --offline --fixture-dir tests/fixtures --work-dir "$$dir" --run-id synthetic; done; echo "$$dir/synthetic/bundle"
verify: lint typecheck schemas test-offline demo-coverage demo-full
clean:
	python -c 'from pathlib import Path; import shutil; [shutil.rmtree(d) for d in map(Path,[".mypy_cache",".ruff_cache",".pytest_cache","htmlcov"]) if d.is_dir() and not d.is_symlink()]; Path(".coverage").unlink(missing_ok=True)'

.PHONY: readiness
readiness:
	$(RUN) python -c 'from peninsula_study.readiness import status; print(status())'
