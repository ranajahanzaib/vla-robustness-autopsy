.PHONY: setup robotics-deps doctor dev test lint typecheck build smoke-test first-experiment analyze report download-model download-data deploy

setup:
	uv sync --locked
	pnpm install --frozen-lockfile

robotics-deps:
	uv sync --locked --extra robotics

doctor:
	uv run vla-autopsy doctor

dev:
	uv run python scripts/dev.py

test:
	uv run python -m unittest discover -s tests -v

lint:
	uv run python -m compileall -q packages
	pnpm run web:check

typecheck:
	uv run mypy packages/autopsy

build:
	uv build
	pnpm run web:check
	pnpm run web:build

smoke-test:
	uv run vla-autopsy experiment plan configs/experiments/smoke.json

first-experiment:
	uv run vla-autopsy experiment plan configs/experiments/initial.json

analyze:
	uv run vla-autopsy analyze

report:
	uv run vla-autopsy report

download-model:
	@printf '%s' "$(MODEL_REVISION)" | grep -Eq '^[[:xdigit:]]{40}$$' || (echo 'Set MODEL_REVISION to a 40-character immutable Hugging Face commit.'; exit 2)
	uv run --locked --extra robotics hf download lerobot/smolvla_robocasa --revision "$(MODEL_REVISION)" --local-dir artifacts/models/smolvla_robocasa

download-data:
	@test -n "$(DATASET_REPO)" || (echo 'Set DATASET_REPO, DATASET_REVISION and DATASET_INCLUDE.'; exit 2)
	@printf '%s' "$(DATASET_REVISION)" | grep -Eq '^[[:xdigit:]]{40}$$' || (echo 'Set DATASET_REVISION to a 40-character immutable commit.'; exit 2)
	@test -n "$(DATASET_INCLUDE)" || (echo 'Set DATASET_INCLUDE to a specific file pattern to avoid large downloads.'; exit 2)
	uv run --locked --extra hub hf download "$(DATASET_REPO)" --repo-type dataset --revision "$(DATASET_REVISION)" --include "$(DATASET_INCLUDE)" --local-dir artifacts/datasets/selected-slice

deploy:
	@test -n "$$(find reports -maxdepth 1 -name '*.html' -print -quit)" || (echo 'No portable HTML reports found. Generate a report before deploying.'; exit 2)
	uv run vla-autopsy cloudflare deploy
