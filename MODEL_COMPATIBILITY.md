# Model and simulator compatibility

## Upstream information checked 2026-12-09

The selected checkpoint is `lerobot/smolvla_robocasa`, with the 12-dimensional RoboCasa action interface documented by the current [LeRobot RoboCasa365 guide](https://huggingface.co/docs/lerobot/main/robocasa). That guide documents a 16-dimensional `observation.state`, 256×256 HWC uint8 images from three named cameras, and the source-to-policy mapping recorded in [`configs/models/smolvla_robocasa.json`](configs/models/smolvla_robocasa.json). It specifically warns that swapping same-shaped camera views can go undetected, so this mapping is explicit and order-sensitive. The config values are upstream schema facts; they are not the result of a local checkpoint inspection.

The guide's evaluation path uses `lerobot-eval --policy.path=lerobot/smolvla_robocasa --env.type=robocasa`, with `CloseFridge`, `OpenCabinet`, `OpenDrawer` and `TurnOffStove` among the task examples. These are reflected in the initial experiment candidate. Task-name availability does not establish that the local simulator, assets or checkpoint revision are compatible.

Current LeRobot installation documentation recommends Python 3.12 and provides the `lerobot[smolvla]` extra. The repository's `robotics` optional dependency resolves LeRobot through the committed `uv.lock`; it is not installed by default. The lock was resolved on 2026-12-09. Re-run `uv lock` and review the resulting diff when intentionally updating dependencies.

The current [LeRobot RoboCasa guide](https://huggingface.co/docs/lerobot/main/robocasa) states that RoboCasa and robosuite are not published on PyPI and that RoboCasa's setup pins LeRobot 0.3.3, conflicting with current LeRobot. Its suggested manual clone/install sequence is not a version-pinned compatibility lock. Selecting upstream commits and resolving the dependency conflict must be followed by an actual environment construction and nominal rollout; therefore the real simulator adapter remains blocked.

## Local state

The local runtime can be inspected with `vla-autopsy doctor`. Import availability alone is not a compatibility certification. The exact checkpoint revision, `train_config.json`, normalization statistics, weight hashes, control frequency and task-level success predicates have not been validated against a simulator in this repository.

Never truncate or pad actions. Before running, compare the checkpoint's loaded feature names, embodiment, camera keys/order, image size, state/action dimensions, task prompt, normalization metadata and control rate against the exact simulator and task revision. Record the model and environment revisions, SHA-256 weight hash and execution hardware in each result export.

The `uv.lock` file resolves the optional policy stack but does not resolve RoboCasa's Git sources, MuJoCo rendering backend, simulator assets or model weights. A successful `make setup` does not establish that those dependencies are ready.
