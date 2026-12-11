# Architecture

The local application uses a Next.js App Router frontend and a loopback Python API:

```mermaid
flowchart LR
  C[JSON experiment config] --> P[Deterministic planner]
  P --> S[SQLite plan registry]
  R[Simulator observation export] --> V[Plan and provenance validation]
  V --> S
  S --> X[Paired analysis and verdict]
  S --> A[Local API]
  X --> A
  A --> W[Next.js dashboard]
  X --> H[Portable HTML report]
```

`packages/autopsy/core.py` owns deterministic plan identities and evidence-based event rules. `analysis.py` validates imported outcomes against the plan and calculates paired metrics, intervals, verdicts and follow-up hypotheses. `store.py` persists plans and observations idempotently. `reports.py` builds portable HTML from analysis only. `server.py` exposes the loopback API. `apps/web` implements the Next.js interface, charts and interaction components. The build does not contain an inference or simulation adapter; the capability endpoint reports this directly. The current LeRobot/RoboCasa dependency conflict must be resolved before implementing that adapter behind the simulation protocol.

SQLite stores experiment plans and per-rollout observation summaries. High-frequency telemetry/video artifact storage and Parquet/DuckDB, worker isolation, SSE and PostgreSQL are not yet implemented.
