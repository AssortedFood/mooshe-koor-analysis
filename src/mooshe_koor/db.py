"""SQLite storage for simulation runs and per-game results."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .engine import GameStats, Winner
from .sim import RunConfig

DEFAULT_DB = Path("mooshe_koor.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at      TEXT NOT NULL,
    num_games       INTEGER NOT NULL,
    max_turns       INTEGER NOT NULL,
    seed            INTEGER,
    primed_min      REAL NOT NULL,
    primed_max      REAL NOT NULL,
    p1_reaction_min REAL NOT NULL,
    p1_reaction_max REAL NOT NULL,
    p2_reaction_min REAL NOT NULL,
    p2_reaction_max REAL NOT NULL,
    p1_strategy     TEXT NOT NULL,
    p1_params       TEXT NOT NULL,
    p2_strategy     TEXT NOT NULL,
    p2_params       TEXT NOT NULL,
    -- summary
    p1_wins         INTEGER NOT NULL,
    p2_wins         INTEGER NOT NULL,
    draws           INTEGER NOT NULL,
    avg_turns       REAL NOT NULL,
    avg_slaps_p1    REAL NOT NULL,
    avg_slaps_p2    REAL NOT NULL,
    avg_pred_p1     REAL NOT NULL,
    avg_pred_p2     REAL NOT NULL,
    avg_false_p1    REAL NOT NULL DEFAULT 0,
    avg_false_p2    REAL NOT NULL DEFAULT 0,
    avg_chal_p1     REAL NOT NULL,
    avg_chal_p2     REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS games (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id              INTEGER NOT NULL REFERENCES runs(id),
    game_index          INTEGER NOT NULL,
    winner              TEXT NOT NULL,
    turns               INTEGER NOT NULL,
    slaps_won_p1        INTEGER NOT NULL,
    slaps_won_p2        INTEGER NOT NULL,
    predicted_slaps_p1  INTEGER NOT NULL,
    predicted_slaps_p2  INTEGER NOT NULL,
    false_slaps_p1      INTEGER NOT NULL DEFAULT 0,
    false_slaps_p2      INTEGER NOT NULL DEFAULT 0,
    challenges_won_p1   INTEGER NOT NULL,
    challenges_won_p2   INTEGER NOT NULL,
    p1_initial_specials INTEGER NOT NULL,
    p2_initial_specials INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_games_run ON games(run_id);
"""


def _connect(path: Path = DEFAULT_DB) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def save_run(
    run_config: RunConfig,
    results: list[GameStats],
    summary: dict[str, Any],
    path: Path = DEFAULT_DB,
) -> int:
    """Save a complete run. Returns the run ID."""
    conn = _connect(path)
    now = datetime.now(timezone.utc).isoformat()

    cur = conn.execute(
        """INSERT INTO runs (
            created_at, num_games, max_turns, seed,
            primed_min, primed_max,
            p1_reaction_min, p1_reaction_max,
            p2_reaction_min, p2_reaction_max,
            p1_strategy, p1_params, p2_strategy, p2_params,
            p1_wins, p2_wins, draws, avg_turns,
            avg_slaps_p1, avg_slaps_p2,
            avg_pred_p1, avg_pred_p2,
            avg_false_p1, avg_false_p2,
            avg_chal_p1, avg_chal_p2
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            now, run_config.num_games, run_config.max_turns, run_config.seed,
            run_config.primed_reaction_range[0], run_config.primed_reaction_range[1],
            run_config.p1_reaction_range[0], run_config.p1_reaction_range[1],
            run_config.p2_reaction_range[0], run_config.p2_reaction_range[1],
            run_config.p1_strategy_name, json.dumps(run_config.p1_strategy_params),
            run_config.p2_strategy_name, json.dumps(run_config.p2_strategy_params),
            summary["p1_wins"], summary["p2_wins"], summary["draws"],
            summary["avg_turns_finished"],
            summary["avg_slaps_p1"], summary["avg_slaps_p2"],
            summary["avg_predicted_slaps_p1"], summary["avg_predicted_slaps_p2"],
            summary["avg_false_slaps_p1"], summary["avg_false_slaps_p2"],
            summary["avg_challenges_p1"], summary["avg_challenges_p2"],
        ),
    )
    run_id = cur.lastrowid

    game_rows = []
    for i, r in enumerate(results):
        game_rows.append((
            run_id, i, r.winner.name, r.turns,
            r.slaps_won_p1, r.slaps_won_p2,
            r.predicted_slaps_p1, r.predicted_slaps_p2,
            r.false_slaps_p1, r.false_slaps_p2,
            r.challenges_won_p1, r.challenges_won_p2,
            r.p1_initial_specials, r.p2_initial_specials,
        ))

    conn.executemany(
        """INSERT INTO games (
            run_id, game_index, winner, turns,
            slaps_won_p1, slaps_won_p2,
            predicted_slaps_p1, predicted_slaps_p2,
            false_slaps_p1, false_slaps_p2,
            challenges_won_p1, challenges_won_p2,
            p1_initial_specials, p2_initial_specials
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        game_rows,
    )

    conn.commit()
    conn.close()
    return run_id


def list_runs(path: Path = DEFAULT_DB) -> list[dict]:
    conn = _connect(path)
    rows = conn.execute(
        """SELECT id, created_at, num_games,
                  p1_strategy, p1_params, p2_strategy, p2_params,
                  p1_wins, p2_wins, draws, avg_turns
           FROM runs ORDER BY id"""
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_run_games(run_id: int, path: Path = DEFAULT_DB) -> list[dict]:
    conn = _connect(path)
    rows = conn.execute(
        "SELECT * FROM games WHERE run_id = ? ORDER BY game_index", (run_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
