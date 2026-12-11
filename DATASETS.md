# Dataset registry

No datasets have been downloaded or ingested. Setup performs no background downloads.

| Source | Intended use | Current status |
|---|---|---|
| DAVIAN-Robotics/robocasa-MG_100 | Demonstration/task schema analysis | Not inspected or downloaded; keep separate from RoboCasa365 simulation results |
| RoboCasa365 via LeRobot | Closed-loop candidate task suite | Upstream task names/schema are documented; simulator/assets are not installed or evaluated |
| DROID single-camera slice | Offline recorded trajectory analysis | Repository, revision, schema, size and license not yet verified |
| `lerobot/smolvla_robocasa` | Candidate policy checkpoint | Compatibility and license chain not verified |

The current LeRobot RoboCasa365 documentation shows the task names used in the initial experiment candidate and an evaluation CLI. It also calls out a version conflict in RoboCasa's setup metadata and requires explicit simulator and asset setup. No task-level compatibility has been verified in this checkout. See [MODEL_COMPATIBILITY.md](MODEL_COMPATIBILITY.md).

Demonstration trajectories are not policy rollouts. Offline action prediction does not establish real-world success. Record exact repository revisions, license, attribution, schema, size and file hashes before ingesting data.
