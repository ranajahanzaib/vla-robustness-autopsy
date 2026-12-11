# Contributing

Contributions should preserve scientific provenance and distinguish plans, synthetic fixtures, demonstrations and executed policy rollouts. Changes to evaluation semantics should update [METHODOLOGY.md](METHODOLOGY.md) and include tests for deterministic planning and data-derived analytics.

Do not commit credentials, generated model weights, datasets, rollout telemetry or video artifacts. Generated runtime data belongs under `artifacts/`, which is excluded from version control.

Before opening a pull request, run `make setup`, `make test`, `make typecheck`, `make lint` and `make build`. Pull requests should explain user-visible changes, any changes to experiment interpretation, and relevant limitations.
