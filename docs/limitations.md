# Current limitations

- The build creates plans, ingests validated observed result exports, analyzes pairs and writes portable HTML reports. It does not itself execute a policy or simulator.
- The capability API reports the simulator as unavailable.
- There are no genuine evaluation results, trajectories, videos or generated reports in this checkout. Unit tests use isolated, labeled synthetic fixtures.
- SQLite stores plans and per-rollout summary observations. High-frequency telemetry/video storage and Parquet, DuckDB and PostgreSQL support are pending.
- The failure event rules are unvalidated and there are no milestone state machines or human annotations.
- Seven families are listed and parameterized at a planning level, but no physical simulator transformations have been implemented.
- Simulator execution, interruption/resumption, workers, SSE, human annotation, detector validation, advanced API pagination/filtering, authentication and Cloudflare deployment are pending.
- Upstream docs were checked for RoboCasa365 task names and model interface. Local model revision/weights, simulator commits, rendering backend, task semantics, asset licenses and actual cross-compatibility remain unverified.

Do not interpret the dashboard as evidence of model robustness or deployment readiness.
