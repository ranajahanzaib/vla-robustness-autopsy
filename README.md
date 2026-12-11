# VLA Autopsy

**Understand what breaks before deployment.** VLA Autopsy is an evidence-led evaluation workspace for designing paired robustness studies of vision-language-action (VLA) policies. It connects controlled stressor plans to validated rollout telemetry, paired degradation metrics, failure evidence, and portable engineering reports.

> **Current status:** Local experiment planning, SQLite registry persistence, validated observation ingestion, paired statistical analysis, portable HTML/JSON/CSV report export, and the Next.js dashboard all work locally. Real `lerobot/smolvla_robocasa` policy execution and simulator perturbation adapters remain blocked on upstream simulator dependency resolution and local asset/model setup. No fabricated evaluation results are included.

![VLA Autopsy Overview Dashboard](docs/screenshots/overview.png)

## Why VLA Autopsy

Evaluating robotic manipulation policies on aggregate nominal success alone hides brittle failure modes under camera shifts, initial pose variations, object layout changes, lighting, or sensor noise. VLA Autopsy enforces a strict separation between **experiment plans**, **observed rollout records**, and **unverified assumptions**:

- **Deterministic paired study design:** Every seed produces one nominal baseline rollout and matched perturbed rollouts across selected stressor families (`camera`, `robot_pose`, `object_layout`, `language`, `lighting`, `background`, `sensor_noise`).
- **Evidence-led provenance:** Plans never count as performance metrics. Result ingestion validates rollout identities against the saved plan and rejects unlabeled demonstrations or synthetic fixtures unless explicitly opted in for testing.
- **Paired degradation analysis:** Computes baseline Wilson 95% confidence intervals, paired breakage rates among baseline successes, and rule-backed failure classifications while keeping infrastructure failures separate.
- **Explainable engineering verdicts:** Evaluates configured acceptance thresholds (`minimum_valid_baseline_rollouts`, `minimum_baseline_success_rate`, `maximum_paired_breakage_rate`) with explicit uncertainty and decision traces—never implying physical deployment certification.
- **Portable static exports:** Generates self-contained HTML, JSON, and CSV reports for offline review or static hosting.

## Dashboard Walkthrough

The local web workspace (`apps/web`) provides an interactive interface backed by the local Python API (`packages/autopsy/server.py`) and SQLite registry (`artifacts/autopsy.sqlite3`). The screenshots below were captured using an explicitly labeled `synthetic_test_fixture` (`--allow-synthetic-fixture`) to demonstrate the populated chart, matrix, failure autopsy, and verdict views without presenting synthetic values as measured simulator results.

| Robustness Matrix                                                                                                       | Failure Autopsy                                                                                 |
| ----------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| ![Robustness Matrix](docs/screenshots/robustness-matrix.png)                                                            | ![Failure Autopsy](docs/screenshots/failure-autopsy.png)                                        |
| Paired breakage rates among baseline successes across perturbation families, with sample counts retained in every cell. | Recorded policy failures with rule-backed classifications, timestamps, and artifact provenance. |

| Task Intelligence                                                                     | Perturbation Lab                                                                                                    |
| ------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| ![Task Intelligence](docs/screenshots/task-intelligence.png)                          | ![Perturbation Lab](docs/screenshots/perturbation-lab.png)                                                          |
| Task-level success rates with Wilson 95% confidence intervals from observed outcomes. | Design deterministic paired studies with live JSON manifest previews and save plans directly to the local registry. |

| Experiment Registry                                                                                          | Engineering Verdict                                                                                   |
| ------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------- |
| ![Experiment Registry](docs/screenshots/experiments.png)                                                     | ![Engineering Verdict](docs/screenshots/engineering-verdict.png)                                      |
| Track planned vs. observed rollout counts, model/suite metadata, and experiment status across saved studies. | Inspect configured acceptance criteria and evidence-backed decision traces with explicit uncertainty. |

## Architecture

```mermaid
flowchart LR
  C[JSON configuration] --> P[Deterministic paired planner]
  P --> D[SQLite local registry]
  D --> A[Local API]
  A --> U[Next.js Dashboard]
  S[Policy + simulator adapter] -. blocked .-> T[Observed result export]
  T --> I[Validated ingestion]
  I --> X[Paired analysis + verdict]
  X --> H[Portable HTML / JSON / CSV report]
```

The planner generates one nominal case per task/seed and one perturbation case per selected family. Result imports must match planned rollout identities and provide exact simulator/model provenance. See [ARCHITECTURE.md](ARCHITECTURE.md), [METHODOLOGY.md](METHODOLOGY.md), [REPRODUCIBILITY.md](REPRODUCIBILITY.md), and [docs/limitations.md](docs/limitations.md).

## Installation & Quick Start

Requires Python 3.12+, [uv](https://docs.astral.sh/uv/), Node.js 22+, and pnpm 10+. Core setup installs the Python package and frontend workspace without downloading model weights or simulator assets.

```bash
make setup
make doctor
make dev
```

`make dev` (via `scripts/dev.py`) starts the local Python API (defaulting to `127.0.0.1:3101`) and the Next.js dashboard (defaulting to `127.0.0.1:3000`, automatically selecting the next available port if occupied). Next.js proxies `/api/*` and `/reports/*` requests to the local API.

## CLI Usage

Validate and plan an experiment from JSON configuration:

```bash
# Check local runtime, packages, and SQLite database integrity
uv run vla-autopsy doctor

# Validate an experiment manifest without writing to the registry
uv run vla-autopsy experiment validate configs/experiments/smoke.json

# Create and persist a deterministic paired plan
uv run vla-autopsy experiment plan configs/experiments/smoke.json --output artifacts/smoke-plan.json
```

`configs/experiments/smoke.json` defines 1 candidate task (`CloseFridge`), 1 seed, and 3 perturbation families (`4` planned cases). `configs/experiments/initial.json` allocates 50 seed blocks across 4 candidate tasks (`200` cases total: 50 nominal and 150 perturbed). These are plans, not executed rollouts, and must not be run until the compatibility blocker in [MODEL_COMPATIBILITY.md](MODEL_COMPATIBILITY.md) is resolved.

Ingest observed results, run paired analysis, and export a portable report once a compatible evaluator produces an export matching [`packages/schemas/results-1.0.0.json`](packages/schemas/results-1.0.0.json):

```bash
uv run vla-autopsy ingest path/to/observations.json
uv run vla-autopsy analyze <experiment-id>
uv run vla-autopsy report <experiment-id> --output reports/<experiment-id>.html
```

## Optional Dependencies & Pinned Downloads

- `make robotics-deps` installs the optional `lerobot[smolvla]` extra from `uv.lock`. This does not install RoboCasa, resolve upstream version conflicts, or download weights/assets.
- Pinned downloads require explicit 40-character immutable Hugging Face commits:
  - Model: `make download-model MODEL_REVISION=<40-char-commit>`
  - Dataset slice: `make download-data DATASET_REPO=<owner/name> DATASET_REVISION=<40-char-commit> DATASET_INCLUDE='<selected pattern>'`
- Static report hosting: see [DEPLOYMENT.md](DEPLOYMENT.md) for deploying generated HTML reports via Wrangler CLI.

## Testing & Verification

```bash
make test       # Run Python unit tests (core, analysis, API)
make lint       # Compile-check Python packages and lint Next.js app
make typecheck  # Run mypy across packages/autopsy
make build      # Build Python wheel/sdist and production Next.js bundle
```

## Model, Environment, and Data References

- Candidate checkpoint: [`lerobot/smolvla_robocasa`](https://huggingface.co/lerobot/smolvla_robocasa) (checkpoint metadata and simulator compatibility unverified; see [MODEL_COMPATIBILITY.md](MODEL_COMPATIBILITY.md))
- RoboCasa project: https://robocasa.ai/
- DROID project: https://droid-dataset.github.io/
- LIBERO-Plus project: https://github.com/Lifelong-Robot-Learning/LIBERO-Plus

See [DATASETS.md](DATASETS.md) and [FAILURE_TAXONOMY.md](FAILURE_TAXONOMY.md) for dataset provenance status and failure classification rules.

## Limitations

Upstream model, dataset, and simulator asset license chains are not verified, and no weights, datasets, or rollout videos are bundled; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Community

See [CONTRIBUTING.md](CONTRIBUTING.md) for development guidance, [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for community standards, and [.github/SECURITY.md](.github/SECURITY.md) for vulnerability reporting.

## License & Custom Work

[![Hire me](https://img.shields.io/badge/Open%20to%20work-work%40withrana.com-brightgreen)](mailto:work@withrana.com) [![LinkedIn](https://img.shields.io/badge/LinkedIn-workwithrana-0A66C2?style=flat&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/workwithrana)
[![Upwork](https://img.shields.io/badge/Upwork-Hire%20Me-14A800?style=flat&logo=upwork&logoColor=white)](https://www.upwork.com/freelancers/~01bbcf6edb91a8df5f)
[![Contra](https://img.shields.io/badge/Contra-Hire%20Me-000000?style=flat)](https://contra.com/ranajahanzaib/)

**License:** MIT, see [LICENSE](LICENSE). Free for personal, academic, and commercial use.

**Author:** Rana Jahanzaib

**Need this built for your stack?** Email me what you're working on: work@withrana.com
