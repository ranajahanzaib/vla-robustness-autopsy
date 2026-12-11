# Reproducibility

Planning hashes use canonical JSON serialization (sorted object keys and stable separators) and SHA-256. Each planned rollout identity includes the experiment ID, task, seed, condition, perturbation and severity. Changing any of these changes the identity.

Ingested rollout records are checked against a saved plan, including rollout identity and simulator/model provenance. Re-importing an identical record is idempotent; conflicting records are rejected. Analyses and portable reports are derived from the persisted records, and synthetic test fixtures require an explicit opt-in and are marked so they cannot be presented as genuine evaluation evidence.

Policy execution is not yet reproducible because the repository has no simulator/policy adapter. It does not seed Python, NumPy, PyTorch or a simulator, restore initial environment states, record the execution hardware, or compare action/policy replay. The `doctor` command reports runtime availability; see [model compatibility](MODEL_COMPATIBILITY.md) for the integration status.
