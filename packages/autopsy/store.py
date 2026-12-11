"""Small local SQLite store for plans and observed rollout records."""
import json
import os
import sqlite3
from pathlib import Path

from .core import stable_hash

DB_PATH = Path(os.environ.get("AUTOPSY_DB", "artifacts/autopsy.sqlite3"))


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("CREATE TABLE IF NOT EXISTS experiments (id TEXT PRIMARY KEY, status TEXT NOT NULL, manifest_hash TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
    db.execute("CREATE TABLE IF NOT EXISTS rollouts (id TEXT PRIMARY KEY, experiment_id TEXT NOT NULL REFERENCES experiments(id), payload TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS rollout_observations (rollout_id TEXT PRIMARY KEY REFERENCES rollouts(id), experiment_id TEXT NOT NULL REFERENCES experiments(id), outcome_status TEXT NOT NULL, payload_hash TEXT NOT NULL, payload TEXT NOT NULL, recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
    db.commit()
    return db


def save_plan(plan):
    db = connect()
    with db:
        db.execute("INSERT OR IGNORE INTO experiments(id,status,manifest_hash,payload) VALUES(?,?,?,?)", (plan["experiment_id"], plan["status"], plan["manifest_hash"], json.dumps(plan)))
        db.executemany("INSERT OR IGNORE INTO rollouts(id,experiment_id,payload) VALUES(?,?,?)", [(r["rollout_id"], plan["experiment_id"], json.dumps(r)) for r in plan["rollouts"]])
    db.close()


def list_experiments():
    db = connect()
    rows = [dict(r) for r in db.execute("""SELECT e.id,e.status,e.manifest_hash,e.created_at,e.payload,
        (SELECT COUNT(*) FROM rollouts r WHERE r.experiment_id=e.id) planned_rollouts,
        (SELECT COUNT(*) FROM rollout_observations o WHERE o.experiment_id=e.id) observed_rollouts
        FROM experiments e ORDER BY e.created_at DESC""")]
    db.close()
    return [{**{k: v for k, v in row.items() if k != "payload"}, "plan": json.loads(row["payload"])} for row in rows]


def get_experiment(experiment_id):
    db = connect()
    row = db.execute("SELECT payload FROM experiments WHERE id=?", (experiment_id,)).fetchone()
    db.close()
    return json.loads(row[0]) if row else None


def get_observations(experiment_id):
    db = connect()
    rows = [json.loads(row[0]) for row in db.execute("SELECT payload FROM rollout_observations WHERE experiment_id=? ORDER BY rollout_id", (experiment_id,))]
    db.close()
    return rows


def list_rollouts(experiment_id):
    experiment = get_experiment(experiment_id)
    if not experiment:
        return None
    observations = {row["rollout_id"]: row for row in get_observations(experiment_id)}
    return [{**plan, "observation": observations.get(plan["rollout_id"])} for plan in experiment.get("rollouts", [])]


def save_observations(experiment_id, rows):
    """Idempotently persist observations; conflicting retry payloads are rejected."""
    db = connect()
    try:
        with db:
            provenance_set = {stable_hash(row.get("source_provenance", {})) for row in rows}
            if len(provenance_set) > 1:
                raise ValueError("One ingestion batch cannot mix model, simulator or source provenance.")
            existing_rows = [json.loads(item[0]) for item in db.execute("SELECT payload FROM rollout_observations WHERE experiment_id=? LIMIT 1", (experiment_id,))]
            if existing_rows and rows and stable_hash(existing_rows[0].get("source_provenance", {})) != stable_hash(rows[0].get("source_provenance", {})):
                raise ValueError("Result provenance differs from previously ingested rollouts for this experiment.")
            for row in rows:
                payload = json.dumps(row, sort_keys=True, separators=(",", ":"))
                digest = stable_hash(row)
                existing = db.execute("SELECT payload_hash FROM rollout_observations WHERE rollout_id=?", (row["rollout_id"],)).fetchone()
                if existing and existing[0] != digest:
                    raise ValueError(f"Conflicting observation already exists for rollout {row['rollout_id']}.")
                db.execute("INSERT OR IGNORE INTO rollout_observations(rollout_id,experiment_id,outcome_status,payload_hash,payload) VALUES(?,?,?,?,?)", (row["rollout_id"], experiment_id, row["outcome_status"], digest, payload))
            planned = db.execute("SELECT COUNT(*) FROM rollouts WHERE experiment_id=?", (experiment_id,)).fetchone()[0]
            observed = db.execute("SELECT COUNT(*) FROM rollout_observations WHERE experiment_id=?", (experiment_id,)).fetchone()[0]
            status = "completed" if planned and observed == planned else "in_progress"
            db.execute("UPDATE experiments SET status=? WHERE id=? AND status!='cancelled'", (status, experiment_id))
    finally:
        db.close()
