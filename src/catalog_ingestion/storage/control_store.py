"""Transactional SQLite control state for run and publication lifecycle."""

from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
from typing import Iterable, Iterator, Mapping

from catalog_ingestion.contracts.serialization import canonical_json_text, to_primitive


_SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    fixture_set_id TEXT NOT NULL,
    input_digest TEXT NOT NULL,
    pipeline_contract_version TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('running', 'completed', 'failed')),
    release_digest TEXT,
    summary_json TEXT
);
CREATE TABLE IF NOT EXISTS publications (
    run_id TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    byte_count INTEGER NOT NULL,
    record_count INTEGER NOT NULL,
    PRIMARY KEY (run_id, relative_path),
    FOREIGN KEY (run_id) REFERENCES runs(run_id)
);
CREATE TABLE IF NOT EXISTS reviews (
    run_id TEXT NOT NULL,
    review_id TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (run_id, review_id),
    FOREIGN KEY (run_id) REFERENCES runs(run_id)
);
CREATE TABLE IF NOT EXISTS quarantines (
    run_id TEXT NOT NULL,
    quarantine_id TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (run_id, quarantine_id),
    FOREIGN KEY (run_id) REFERENCES runs(run_id)
);
"""


class ControlStoreConflict(RuntimeError):
    """Raised when deterministic control state conflicts with existing state."""


class ControlStore:
    def __init__(self, database_path: Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.database_path)
        self._connection.row_factory = sqlite3.Row
        self._connection.executescript(_SCHEMA)
        self._connection.commit()

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "ControlStore":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        self._connection.execute("BEGIN IMMEDIATE")
        try:
            yield self._connection
        except Exception:
            self._connection.rollback()
            raise
        else:
            self._connection.commit()

    def begin_run(
        self,
        *,
        run_id: str,
        fixture_set_id: str,
        input_digest: str,
        pipeline_contract_version: str,
    ) -> str:
        with self.transaction() as connection:
            row = connection.execute(
                "SELECT * FROM runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            if row is None:
                connection.execute(
                    """
                    INSERT INTO runs(
                        run_id, fixture_set_id, input_digest,
                        pipeline_contract_version, status
                    ) VALUES (?, ?, ?, ?, 'running')
                    """,
                    (run_id, fixture_set_id, input_digest, pipeline_contract_version),
                )
                return "created"
            expected = (fixture_set_id, input_digest, pipeline_contract_version)
            actual = (
                row["fixture_set_id"],
                row["input_digest"],
                row["pipeline_contract_version"],
            )
            if actual != expected:
                raise ControlStoreConflict("existing run identity does not match the requested inputs")
            if row["status"] == "failed":
                connection.execute(
                    "UPDATE runs SET status = 'running', release_digest = NULL, summary_json = NULL WHERE run_id = ?",
                    (run_id,),
                )
                return "resumed"
            return str(row["status"])

    def complete_run(
        self,
        *,
        run_id: str,
        release_digest: str,
        summary: Mapping[str, object],
    ) -> None:
        summary_json = canonical_json_text(summary)
        with self.transaction() as connection:
            row = connection.execute(
                "SELECT status, release_digest, summary_json FROM runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            if row is None:
                raise ControlStoreConflict("run was not registered")
            if row["status"] == "completed":
                if row["release_digest"] != release_digest or row["summary_json"] != summary_json:
                    raise ControlStoreConflict("completed run state conflicts with replay output")
                return
            connection.execute(
                """
                UPDATE runs
                SET status = 'completed', release_digest = ?, summary_json = ?
                WHERE run_id = ?
                """,
                (release_digest, summary_json, run_id),
            )

    def fail_run(self, *, run_id: str) -> None:
        with self.transaction() as connection:
            connection.execute(
                "UPDATE runs SET status = 'failed' WHERE run_id = ?",
                (run_id,),
            )

    def record_publications(
        self,
        *,
        run_id: str,
        artifacts: Iterable[Mapping[str, object]],
    ) -> None:
        with self.transaction() as connection:
            for artifact in artifacts:
                values = (
                    run_id,
                    str(artifact["relative_path"]),
                    str(artifact["sha256"]),
                    int(artifact["byte_count"]),
                    int(artifact["record_count"]),
                )
                row = connection.execute(
                    "SELECT sha256, byte_count, record_count FROM publications WHERE run_id = ? AND relative_path = ?",
                    (run_id, values[1]),
                ).fetchone()
                if row is None:
                    connection.execute(
                        "INSERT INTO publications VALUES (?, ?, ?, ?, ?)",
                        values,
                    )
                elif (row["sha256"], row["byte_count"], row["record_count"]) != values[2:]:
                    raise ControlStoreConflict("publication ledger conflicts with existing content")

    def record_reviews(
        self,
        *,
        run_id: str,
        reviews: Iterable[object],
    ) -> None:
        with self.transaction() as connection:
            for review in reviews:
                primitive = to_primitive(review)
                review_id = str(primitive["review_id"])
                reason_code = str(primitive["reason_code"])
                payload_json = canonical_json_text(primitive)
                self._insert_or_verify(
                    connection,
                    table="reviews",
                    key_column="review_id",
                    key=review_id,
                    run_id=run_id,
                    reason_code=reason_code,
                    payload_json=payload_json,
                )

    def record_quarantines(
        self,
        *,
        run_id: str,
        quarantines: Iterable[object],
    ) -> None:
        with self.transaction() as connection:
            for quarantine in quarantines:
                primitive = to_primitive(quarantine)
                quarantine_id = str(primitive["quarantine_id"])
                reason_code = str(primitive["reason_code"])
                payload_json = canonical_json_text(primitive)
                self._insert_or_verify(
                    connection,
                    table="quarantines",
                    key_column="quarantine_id",
                    key=quarantine_id,
                    run_id=run_id,
                    reason_code=reason_code,
                    payload_json=payload_json,
                )

    @staticmethod
    def _insert_or_verify(
        connection: sqlite3.Connection,
        *,
        table: str,
        key_column: str,
        key: str,
        run_id: str,
        reason_code: str,
        payload_json: str,
    ) -> None:
        row = connection.execute(
            f"SELECT reason_code, payload_json FROM {table} WHERE run_id = ? AND {key_column} = ?",
            (run_id, key),
        ).fetchone()
        if row is None:
            connection.execute(
                f"INSERT INTO {table}(run_id, {key_column}, reason_code, payload_json) VALUES (?, ?, ?, ?)",
                (run_id, key, reason_code, payload_json),
            )
        elif (row["reason_code"], row["payload_json"]) != (reason_code, payload_json):
            raise ControlStoreConflict(f"{table} ledger conflicts with existing content")

    def get_run(self, run_id: str) -> dict[str, object] | None:
        row = self._connection.execute(
            "SELECT * FROM runs WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        return dict(row) if row is not None else None
