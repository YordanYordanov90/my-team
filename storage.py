"""SQLite persistence for requests, runs, messages, and usage."""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal

PROGRESS_EVENTS_VERSION = 2
SCHEMA_VERSION = PROGRESS_EVENTS_VERSION


class ProgressEventKind(StrEnum):
    TOOL_STARTED = "tool_started"
    TOOL_COMPLETED = "tool_completed"
    TOOL_FAILED = "tool_failed"
    DELIVERY_CHANGED = "delivery_changed"


class RunStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    INTERRUPTED = "interrupted"


class DeliveryState(StrEnum):
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"


class RequestDisposition(StrEnum):
    CLAIMED = "claimed"
    BUSY = "busy"
    DUPLICATE = "duplicate"


@dataclass(frozen=True)
class RequestKey:
    workspace_id: str
    conversation_id: str
    message_ts: str

    def as_tuple(self) -> tuple[str, str, str]:
        return (self.workspace_id, self.conversation_id, self.message_ts)


@dataclass
class RunRecord:
    id: str
    root_run_id: str
    parent_run_id: str | None
    agent_id: str
    workspace_id: str
    conversation_id: str
    channel_id: str | None
    thread_ts: str | None
    message_ts: str
    binding_agent_id: str
    status: RunStatus
    started_at: str
    ended_at: str | None
    failure_summary: str | None
    answer: str | None
    delivery_state: DeliveryState
    delivery_error: str | None
    usage_json: str | None
    slack_permalink: str | None
    is_root: bool


@dataclass(frozen=True)
class ProgressEvent:
    id: int
    run_id: str
    root_run_id: str
    kind: ProgressEventKind
    occurred_at: str
    tool_id: str | None
    invocation_id: str | None
    outcome: str | None
    delivery_state: str | None
    delivery_error: str | None


@dataclass
class HistoryMessage:
    author: str
    role: str
    content: str
    message_ts: str | None = None


@dataclass(frozen=True)
class RootTaskFilters:
    workspace_id: str
    lead_agent_id: str | None = None
    contributor_agent_id: str | None = None
    source_kind: Literal["dm", "channel"] | None = None
    status: RunStatus | None = None
    started_at_min: str | None = None
    started_at_max: str | None = None
    search: str | None = None
    search_agent_ids: tuple[str, ...] = ()


class Storage:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def connect(self, *, readonly: bool = False) -> Iterator[sqlite3.Connection]:
        uri = f"{self.path.resolve().as_uri()}?mode={'ro' if readonly else 'rwc'}"
        conn = sqlite3.connect(uri, uri=True, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            if not readonly:
                conn.commit()
        finally:
            conn.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            current = conn.execute("PRAGMA user_version").fetchone()[0]
            if current == 0:
                self._create_schema(conn)
                conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif current < SCHEMA_VERSION:
                self._migrate(conn, current)
                conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def _create_schema(self, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS requests (
                workspace_id TEXT NOT NULL,
                conversation_id TEXT NOT NULL,
                message_ts TEXT NOT NULL,
                disposition TEXT NOT NULL,
                run_id TEXT,
                created_at TEXT NOT NULL,
                PRIMARY KEY (workspace_id, conversation_id, message_ts)
            );

            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY,
                root_run_id TEXT NOT NULL,
                parent_run_id TEXT,
                agent_id TEXT NOT NULL,
                binding_agent_id TEXT NOT NULL,
                workspace_id TEXT NOT NULL,
                conversation_id TEXT NOT NULL,
                channel_id TEXT,
                thread_ts TEXT,
                message_ts TEXT NOT NULL,
                status TEXT NOT NULL,
                started_at TEXT NOT NULL,
                ended_at TEXT,
                failure_summary TEXT,
                answer TEXT,
                delivery_state TEXT NOT NULL,
                delivery_error TEXT,
                usage_json TEXT,
                slack_permalink TEXT,
                is_root INTEGER NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_runs_root ON runs(root_run_id);
            CREATE INDEX IF NOT EXISTS idx_runs_status ON runs(status, is_root);

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workspace_id TEXT NOT NULL,
                scope_kind TEXT NOT NULL,
                scope_id TEXT NOT NULL,
                thread_ts TEXT,
                addressed_app_id TEXT,
                author TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                message_ts TEXT,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_messages_scope
                ON messages(workspace_id, scope_kind, scope_id, thread_ts, created_at);
            """
        )
        self._create_progress_events_table(conn)

    def _create_progress_events_table(self, conn: sqlite3.Connection) -> None:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS progress_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                root_run_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                tool_id TEXT,
                invocation_id TEXT,
                outcome TEXT,
                delivery_state TEXT,
                delivery_error TEXT,
                FOREIGN KEY (run_id) REFERENCES runs(id)
            );

            CREATE INDEX IF NOT EXISTS idx_progress_events_root
                ON progress_events(root_run_id, id);
            CREATE INDEX IF NOT EXISTS idx_progress_events_run
                ON progress_events(run_id, id);
            """
        )

    def _migrate(self, conn: sqlite3.Connection, from_version: int) -> None:
        if from_version < PROGRESS_EVENTS_VERSION:
            self._create_progress_events_table(conn)

    def mark_interrupted_runs(self) -> int:
        now = _utc_now()
        with self.connect() as conn:
            cur = conn.execute(
                """
                UPDATE runs SET status = ?, ended_at = ?
                WHERE status = ?
                """,
                (RunStatus.INTERRUPTED, now, RunStatus.RUNNING),
            )
            return cur.rowcount

    def get_active_root_run(
        self, *, workspace_id: str | None = None
    ) -> RunRecord | None:
        with self.connect(readonly=True) as conn:
            if workspace_id is None:
                query = """
                    SELECT * FROM runs
                    WHERE is_root = 1 AND status = ?
                    ORDER BY started_at DESC LIMIT 1
                """
                params: tuple[Any, ...] = (RunStatus.RUNNING,)
            else:
                query = """
                    SELECT * FROM runs
                    WHERE is_root = 1 AND status = ? AND workspace_id = ?
                    ORDER BY started_at DESC LIMIT 1
                """
                params = (RunStatus.RUNNING, workspace_id)
            row = conn.execute(query, params).fetchone()
        return _row_to_run(row) if row else None

    def interrupt_children(self, root_id: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE runs SET status = ?, ended_at = ? WHERE root_run_id = ? AND is_root = 0 AND status = ?",
                (RunStatus.INTERRUPTED, _utc_now(), root_id, RunStatus.RUNNING),
            )

    def claim_request(
        self,
        key: RequestKey,
        *,
        agent_id: str,
        binding_agent_id: str,
        channel_id: str | None,
        thread_ts: str | None,
    ) -> tuple[RequestDisposition, RunRecord | None]:
        now = _utc_now()
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                """
                SELECT disposition, run_id FROM requests
                WHERE workspace_id = ? AND conversation_id = ? AND message_ts = ?
                """,
                key.as_tuple(),
            ).fetchone()
            if existing:
                return RequestDisposition.DUPLICATE, None

            active = conn.execute(
                """
                SELECT id FROM runs WHERE is_root = 1 AND status = ? LIMIT 1
                """,
                (RunStatus.RUNNING,),
            ).fetchone()
            if active:
                conn.execute(
                    """
                    INSERT INTO requests (
                        workspace_id, conversation_id, message_ts, disposition, run_id, created_at
                    ) VALUES (?, ?, ?, ?, NULL, ?)
                    """,
                    (*key.as_tuple(), RequestDisposition.BUSY, now),
                )
                return RequestDisposition.BUSY, None

            run_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO runs (
                    id, root_run_id, parent_run_id, agent_id, binding_agent_id,
                    workspace_id, conversation_id, channel_id, thread_ts, message_ts,
                    status, started_at, ended_at, failure_summary, answer,
                    delivery_state, delivery_error, usage_json, slack_permalink, is_root
                ) VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, NULL, ?, NULL, NULL, NULL, 1)
                """,
                (
                    run_id,
                    run_id,
                    agent_id,
                    binding_agent_id,
                    key.workspace_id,
                    key.conversation_id,
                    channel_id,
                    thread_ts,
                    key.message_ts,
                    RunStatus.RUNNING,
                    now,
                    DeliveryState.PENDING,
                ),
            )
            conn.execute(
                """
                INSERT INTO requests (
                    workspace_id, conversation_id, message_ts, disposition, run_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (*key.as_tuple(), RequestDisposition.CLAIMED, run_id, now),
            )
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return RequestDisposition.CLAIMED, _row_to_run(row)

    def finish_run(
        self,
        run_id: str,
        *,
        status: RunStatus,
        answer: str | None = None,
        failure_summary: str | None = None,
        usage: dict[str, Any] | None = None,
    ) -> None:
        now = _utc_now()
        usage_json = json.dumps(usage) if usage is not None else None
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE runs
                SET status = ?, ended_at = ?, answer = ?, failure_summary = ?, usage_json = ?
                WHERE id = ?
                """,
                (status, now, answer, failure_summary, usage_json, run_id),
            )

    def update_delivery(
        self,
        run_id: str,
        *,
        state: DeliveryState,
        error: str | None = None,
        permalink: str | None = None,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE runs
                SET delivery_state = ?, delivery_error = ?,
                    slack_permalink = COALESCE(?, slack_permalink)
                WHERE id = ?
                """,
                (state, error, permalink, run_id),
            )

    def insert_progress_event(
        self,
        *,
        run_id: str,
        root_run_id: str,
        kind: ProgressEventKind | str,
        tool_id: str | None = None,
        invocation_id: str | None = None,
        outcome: str | None = None,
        delivery_state: str | None = None,
        delivery_error: str | None = None,
        occurred_at: str | None = None,
    ) -> int:
        kind_value = kind.value if isinstance(kind, ProgressEventKind) else kind
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO progress_events (
                    run_id, root_run_id, kind, occurred_at,
                    tool_id, invocation_id, outcome, delivery_state, delivery_error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    root_run_id,
                    kind_value,
                    occurred_at or _utc_now(),
                    tool_id,
                    invocation_id,
                    outcome,
                    delivery_state,
                    delivery_error,
                ),
            )
            return int(cur.lastrowid)

    def list_progress_events_for_root(
        self, *, workspace_id: str, root_run_id: str
    ) -> list[ProgressEvent]:
        with self.connect(readonly=True) as conn:
            # The viewer can read run milestones before the runtime migrates v1.
            if conn.execute("PRAGMA user_version").fetchone()[0] < PROGRESS_EVENTS_VERSION:
                return []
            rows = conn.execute(
                """
                SELECT e.* FROM progress_events e
                INNER JOIN runs r ON r.id = e.run_id
                WHERE e.root_run_id = ? AND r.workspace_id = ?
                ORDER BY e.id ASC
                """,
                (root_run_id, workspace_id),
            ).fetchall()
        return [_row_to_progress_event(row) for row in rows]

    def get_run(self, run_id: str) -> RunRecord | None:
        with self.connect(readonly=True) as conn:
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return _row_to_run(row) if row else None

    def create_child_run(
        self,
        *,
        root_run_id: str,
        parent_run_id: str,
        agent_id: str,
        binding_agent_id: str,
        workspace_id: str,
        conversation_id: str,
        channel_id: str | None,
        thread_ts: str | None,
        message_ts: str,
    ) -> RunRecord:
        run_id = str(uuid.uuid4())
        now = _utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO runs (
                    id, root_run_id, parent_run_id, agent_id, binding_agent_id,
                    workspace_id, conversation_id, channel_id, thread_ts, message_ts,
                    status, started_at, ended_at, failure_summary, answer,
                    delivery_state, delivery_error, usage_json, slack_permalink, is_root
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, NULL, ?, NULL, NULL, NULL, 0)
                """,
                (
                    run_id,
                    root_run_id,
                    parent_run_id,
                    agent_id,
                    binding_agent_id,
                    workspace_id,
                    conversation_id,
                    channel_id,
                    thread_ts,
                    message_ts,
                    RunStatus.RUNNING,
                    now,
                    DeliveryState.PENDING,
                ),
            )
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return _row_to_run(row)

    def list_child_runs(self, parent_run_id: str) -> list[RunRecord]:
        with self.connect(readonly=True) as conn:
            rows = conn.execute(
                "SELECT * FROM runs WHERE parent_run_id = ? ORDER BY started_at",
                (parent_run_id,),
            ).fetchall()
        return [_row_to_run(r) for r in rows]

    def list_runs_for_root(
        self, *, workspace_id: str, root_run_id: str
    ) -> list[RunRecord]:
        with self.connect(readonly=True) as conn:
            rows = conn.execute(
                """
                SELECT * FROM runs
                WHERE workspace_id = ? AND root_run_id = ? AND is_root = 0
                ORDER BY started_at, id
                """,
                (workspace_id, root_run_id),
            ).fetchall()
        return [_row_to_run(r) for r in rows]

    def list_all_runs_for_root(
        self, *, workspace_id: str, root_run_id: str
    ) -> list[RunRecord]:
        with self.connect(readonly=True) as conn:
            rows = conn.execute(
                """
                SELECT * FROM runs
                WHERE workspace_id = ? AND root_run_id = ?
                ORDER BY started_at, id
                """,
                (workspace_id, root_run_id),
            ).fetchall()
        return [_row_to_run(r) for r in rows]

    def list_recent_finished_roots(
        self, *, workspace_id: str, limit: int = 20
    ) -> list[RunRecord]:
        finished = (
            RunStatus.COMPLETED,
            RunStatus.FAILED,
            RunStatus.INTERRUPTED,
        )
        placeholders = ", ".join("?" for _ in finished)
        with self.connect(readonly=True) as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM runs
                WHERE workspace_id = ? AND is_root = 1
                  AND status IN ({placeholders})
                ORDER BY COALESCE(ended_at, started_at) DESC, id DESC
                LIMIT ?
                """,
                (workspace_id, *finished, limit),
            ).fetchall()
        return [_row_to_run(r) for r in rows]

    def summarize_roots_for_period(
        self,
        *,
        workspace_id: str,
        period_start: str,
        period_end: str,
    ) -> tuple[int, int, int, int | None, int | None, bool]:
        """Return started, finished, failed/interrupted, tokens, requests, usage_complete."""
        with self.connect(readonly=True) as conn:
            started_row = conn.execute(
                """
                SELECT COUNT(*) FROM runs
                WHERE workspace_id = ? AND is_root = 1
                  AND started_at >= ? AND started_at < ?
                """,
                (workspace_id, period_start, period_end),
            ).fetchone()
            finished_row = conn.execute(
                """
                SELECT COUNT(*) FROM runs
                WHERE workspace_id = ? AND is_root = 1
                  AND status = ? AND ended_at >= ? AND ended_at < ?
                """,
                (
                    workspace_id,
                    RunStatus.COMPLETED,
                    period_start,
                    period_end,
                ),
            ).fetchone()
            failed_row = conn.execute(
                """
                SELECT COUNT(*) FROM runs
                WHERE workspace_id = ? AND is_root = 1
                  AND status IN (?, ?) AND ended_at >= ? AND ended_at < ?
                """,
                (
                    workspace_id,
                    RunStatus.FAILED,
                    RunStatus.INTERRUPTED,
                    period_start,
                    period_end,
                ),
            ).fetchone()
            usage_rows = conn.execute(
                """
                SELECT usage_json FROM runs
                WHERE workspace_id = ? AND is_root = 1
                  AND started_at >= ? AND started_at < ?
                """,
                (workspace_id, period_start, period_end),
            ).fetchall()

        roots_started = int(started_row[0])
        roots_finished = int(finished_row[0])
        roots_failed = int(failed_row[0])

        total_tokens = 0
        total_requests = 0
        roots_with_usage = 0
        for row in usage_rows:
            raw = row["usage_json"]
            if not raw:
                continue
            roots_with_usage += 1
            try:
                usage = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(usage, dict):
                continue
            tokens = usage.get("total_tokens")
            requests = usage.get("requests")
            if isinstance(tokens, int):
                total_tokens += tokens
            if isinstance(requests, int):
                total_requests += requests

        usage_complete = roots_started == 0 or roots_with_usage == roots_started
        return (
            roots_started,
            roots_finished,
            roots_failed,
            total_tokens if roots_with_usage else None,
            total_requests if roots_with_usage else None,
            usage_complete,
        )

    def roots_by_status_started_in_period(
        self,
        *,
        workspace_id: str,
        period_start: str,
        period_end: str,
    ) -> dict[RunStatus, int]:
        with self.connect(readonly=True) as conn:
            rows = conn.execute(
                """
                SELECT status, COUNT(*) AS count FROM runs
                WHERE workspace_id = ? AND is_root = 1
                  AND started_at >= ? AND started_at < ?
                GROUP BY status
                """,
                (workspace_id, period_start, period_end),
            ).fetchall()
        counts = {status: 0 for status in RunStatus}
        for row in rows:
            try:
                status = RunStatus(row["status"])
            except ValueError:
                continue
            counts[status] = int(row["count"])
        return counts

    def roots_missing_usage_started_in_period(
        self,
        *,
        workspace_id: str,
        period_start: str,
        period_end: str,
    ) -> int:
        with self.connect(readonly=True) as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) FROM runs
                WHERE workspace_id = ? AND is_root = 1
                  AND started_at >= ? AND started_at < ?
                  AND (usage_json IS NULL OR usage_json = '')
                """,
                (workspace_id, period_start, period_end),
            ).fetchone()
        return int(row[0])

    def average_finished_root_duration_seconds_started_in_period(
        self,
        *,
        workspace_id: str,
        period_start: str,
        period_end: str,
    ) -> int | None:
        finished = (RunStatus.COMPLETED, RunStatus.FAILED, RunStatus.INTERRUPTED)
        placeholders = ", ".join("?" for _ in finished)
        with self.connect(readonly=True) as conn:
            rows = conn.execute(
                f"""
                SELECT started_at, ended_at FROM runs
                WHERE workspace_id = ? AND is_root = 1
                  AND started_at >= ? AND started_at < ?
                  AND status IN ({placeholders})
                  AND ended_at IS NOT NULL
                """,
                (workspace_id, period_start, period_end, *finished),
            ).fetchall()
        durations: list[float] = []
        for row in rows:
            try:
                started = datetime.fromisoformat(row["started_at"])
                ended = datetime.fromisoformat(row["ended_at"])
            except (TypeError, ValueError):
                continue
            if ended.tzinfo is None:
                ended = ended.replace(tzinfo=UTC)
            if started.tzinfo is None:
                started = started.replace(tzinfo=UTC)
            delta = (ended - started).total_seconds()
            if delta >= 0:
                durations.append(delta)
        if not durations:
            return None
        return int(sum(durations) / len(durations))

    def participation_started_in_period(
        self,
        *,
        workspace_id: str,
        period_start: str,
        period_end: str,
    ) -> tuple[dict[str, int], dict[str, int]]:
        with self.connect(readonly=True) as conn:
            lead_rows = conn.execute(
                """
                SELECT agent_id, COUNT(*) AS count FROM runs
                WHERE workspace_id = ? AND is_root = 1
                  AND started_at >= ? AND started_at < ?
                GROUP BY agent_id
                """,
                (workspace_id, period_start, period_end),
            ).fetchall()
            contrib_rows = conn.execute(
                """
                SELECT c.agent_id AS agent_id, COUNT(DISTINCT c.root_run_id) AS count
                FROM runs c
                INNER JOIN runs r ON r.id = c.root_run_id AND r.is_root = 1
                WHERE r.workspace_id = ?
                  AND r.started_at >= ? AND r.started_at < ?
                  AND c.is_root = 0 AND c.agent_id <> r.agent_id
                GROUP BY c.agent_id
                """,
                (workspace_id, period_start, period_end),
            ).fetchall()
        leads = {row["agent_id"]: int(row["count"]) for row in lead_rows}
        contributions = {row["agent_id"]: int(row["count"]) for row in contrib_rows}
        return leads, contributions

    def save_message(
        self,
        *,
        workspace_id: str,
        scope_kind: str,
        scope_id: str,
        thread_ts: str | None,
        addressed_app_id: str | None,
        author: str,
        role: str,
        content: str,
        message_ts: str | None = None,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO messages (
                    workspace_id, scope_kind, scope_id, thread_ts, addressed_app_id,
                    author, role, content, message_ts, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    workspace_id,
                    scope_kind,
                    scope_id,
                    thread_ts,
                    addressed_app_id,
                    author,
                    role,
                    content,
                    message_ts,
                    _utc_now(),
                ),
            )

    def load_history(
        self,
        *,
        workspace_id: str,
        scope_kind: str,
        scope_id: str,
        thread_ts: str | None,
        addressed_app_id: str | None,
        message_limit: int,
        char_limit: int,
        exclude_message_ts: str | None = None,
    ) -> list[HistoryMessage]:
        query = """
            SELECT author, role, content, message_ts FROM messages
            WHERE workspace_id = ? AND scope_kind = ? AND scope_id = ?
        """
        params: list[Any] = [workspace_id, scope_kind, scope_id]
        if thread_ts is None:
            query += " AND thread_ts IS NULL"
        else:
            query += " AND thread_ts = ?"
            params.append(thread_ts)
        if addressed_app_id is not None:
            query += " AND addressed_app_id = ?"
            params.append(addressed_app_id)
        if exclude_message_ts is not None:
            query += " AND (message_ts IS NULL OR message_ts <> ?)"
            params.append(exclude_message_ts)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(message_limit)
        with self.connect(readonly=True) as conn:
            rows = conn.execute(query, params).fetchall()
        messages = [
            HistoryMessage(
                author=row["author"],
                role=row["role"],
                content=row["content"],
                message_ts=row["message_ts"],
            )
            for row in reversed(rows)
        ]
        return _trim_history(messages, char_limit)

    def _filtered_root_runs_where(self, filters: RootTaskFilters) -> tuple[str, list[Any]]:
        clauses = ["r.workspace_id = ?", "r.is_root = 1"]
        params: list[Any] = [filters.workspace_id]
        if filters.lead_agent_id is not None:
            clauses.append("r.agent_id = ?")
            params.append(filters.lead_agent_id)
        if filters.source_kind == "dm":
            clauses.append("r.channel_id IS NULL")
        elif filters.source_kind == "channel":
            clauses.append("r.channel_id IS NOT NULL")
        if filters.status is not None:
            clauses.append("r.status = ?")
            params.append(filters.status.value)
        if filters.started_at_min is not None:
            clauses.append("r.started_at >= ?")
            params.append(filters.started_at_min)
        if filters.started_at_max is not None:
            clauses.append("r.started_at < ?")
            params.append(filters.started_at_max)
        if filters.contributor_agent_id is not None:
            clauses.append(
                """
                (
                    r.agent_id = ? OR EXISTS (
                        SELECT 1 FROM runs c
                        WHERE c.workspace_id = r.workspace_id
                          AND c.root_run_id = r.id
                          AND c.agent_id = ?
                    )
                )
                """
            )
            params.extend(
                [filters.contributor_agent_id, filters.contributor_agent_id]
            )
        if filters.search:
            term = filters.search.strip().lower().removeprefix("#")
            like = f"%{term}%"
            short_prefix = f"{term}%"
            search_parts = [
                "LOWER(r.id) LIKE ?",
                "LOWER(REPLACE(r.id, '-', '')) LIKE ?",
                "LOWER(SUBSTR(REPLACE(r.id, '-', ''), 1, 6)) LIKE ?",
                "LOWER(r.agent_id) LIKE ?",
                "(? = 'dm' AND r.channel_id IS NULL)",
                "(? = 'channel' AND r.channel_id IS NOT NULL)",
            ]
            search_params: list[Any] = [like, like, short_prefix, like, term, term]
            if filters.search_agent_ids:
                placeholders = ", ".join("?" for _ in filters.search_agent_ids)
                search_parts.append(f"r.agent_id IN ({placeholders})")
                search_params.extend(filters.search_agent_ids)
            clauses.append(f"({' OR '.join(search_parts)})")
            params.extend(search_params)
        return " AND ".join(clauses), params

    def count_filtered_root_runs(self, filters: RootTaskFilters) -> int:
        where_sql, params = self._filtered_root_runs_where(filters)
        with self.connect(readonly=True) as conn:
            row = conn.execute(
                f"SELECT COUNT(*) FROM runs r WHERE {where_sql}",
                params,
            ).fetchone()
        return int(row[0])

    def list_filtered_root_runs(
        self,
        filters: RootTaskFilters,
        *,
        limit: int,
        offset: int,
    ) -> list[RunRecord]:
        where_sql, params = self._filtered_root_runs_where(filters)
        with self.connect(readonly=True) as conn:
            rows = conn.execute(
                f"""
                SELECT r.* FROM runs r
                WHERE {where_sql}
                ORDER BY r.started_at DESC, r.id DESC
                LIMIT ? OFFSET ?
                """,
                [*params, limit, offset],
            ).fetchall()
        return [_row_to_run(r) for r in rows]

    def participant_agent_ids_for_roots(
        self,
        *,
        workspace_id: str,
        root_run_ids: list[str],
    ) -> dict[str, list[str]]:
        if not root_run_ids:
            return {}
        placeholders = ", ".join("?" for _ in root_run_ids)
        with self.connect(readonly=True) as conn:
            rows = conn.execute(
                f"""
                SELECT root_run_id, agent_id FROM runs
                WHERE workspace_id = ? AND root_run_id IN ({placeholders})
                """,
                [workspace_id, *root_run_ids],
            ).fetchall()
        by_root: dict[str, set[str]] = {rid: set() for rid in root_run_ids}
        for row in rows:
            root_id = row["root_run_id"]
            if root_id in by_root:
                by_root[root_id].add(row["agent_id"])
        return {root_id: sorted(ids) for root_id, ids in by_root.items()}

    def distinct_agent_ids(self, *, workspace_id: str) -> list[str]:
        with self.connect(readonly=True) as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT agent_id FROM runs
                WHERE workspace_id = ?
                ORDER BY agent_id
                """,
                (workspace_id,),
            ).fetchall()
        return [row["agent_id"] for row in rows]

    def count_contribution_root_runs(
        self,
        *,
        workspace_id: str,
        contributor_agent_id: str,
    ) -> int:
        with self.connect(readonly=True) as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) FROM runs r
                WHERE r.workspace_id = ? AND r.is_root = 1
                  AND r.agent_id <> ?
                  AND EXISTS (
                    SELECT 1 FROM runs c
                    WHERE c.workspace_id = r.workspace_id
                      AND c.root_run_id = r.id
                      AND c.agent_id = ?
                      AND c.is_root = 0
                  )
                """,
                (workspace_id, contributor_agent_id, contributor_agent_id),
            ).fetchone()
        return int(row[0])

    def list_contribution_root_runs(
        self,
        *,
        workspace_id: str,
        contributor_agent_id: str,
        limit: int,
        offset: int,
    ) -> list[RunRecord]:
        with self.connect(readonly=True) as conn:
            rows = conn.execute(
                """
                SELECT r.* FROM runs r
                WHERE r.workspace_id = ? AND r.is_root = 1
                  AND r.agent_id <> ?
                  AND EXISTS (
                    SELECT 1 FROM runs c
                    WHERE c.workspace_id = r.workspace_id
                      AND c.root_run_id = r.id
                      AND c.agent_id = ?
                      AND c.is_root = 0
                  )
                ORDER BY r.started_at DESC, r.id DESC
                LIMIT ? OFFSET ?
                """,
                (
                    workspace_id,
                    contributor_agent_id,
                    contributor_agent_id,
                    limit,
                    offset,
                ),
            ).fetchall()
        return [_row_to_run(r) for r in rows]

    def list_recent_root_runs(
        self, limit: int = 20, *, workspace_id: str | None = None
    ) -> list[RunRecord]:
        with self.connect(readonly=True) as conn:
            if workspace_id is None:
                rows = conn.execute(
                    """
                    SELECT * FROM runs WHERE is_root = 1
                    ORDER BY started_at DESC LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM runs
                    WHERE is_root = 1 AND workspace_id = ?
                    ORDER BY started_at DESC LIMIT ?
                    """,
                    (workspace_id, limit),
                ).fetchall()
        return [_row_to_run(r) for r in rows]


def _trim_history(messages: list[HistoryMessage], char_limit: int) -> list[HistoryMessage]:
    total = 0
    kept: list[HistoryMessage] = []
    for msg in reversed(messages):
        total += len(msg.content)
        if total > char_limit:
            break
        kept.append(msg)
    return list(reversed(kept))


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _row_to_progress_event(row: sqlite3.Row) -> ProgressEvent:
    return ProgressEvent(
        id=row["id"],
        run_id=row["run_id"],
        root_run_id=row["root_run_id"],
        kind=ProgressEventKind(row["kind"]),
        occurred_at=row["occurred_at"],
        tool_id=row["tool_id"],
        invocation_id=row["invocation_id"],
        outcome=row["outcome"],
        delivery_state=row["delivery_state"],
        delivery_error=row["delivery_error"],
    )


def _row_to_run(row: sqlite3.Row) -> RunRecord:
    return RunRecord(
        id=row["id"],
        root_run_id=row["root_run_id"],
        parent_run_id=row["parent_run_id"],
        agent_id=row["agent_id"],
        workspace_id=row["workspace_id"],
        conversation_id=row["conversation_id"],
        channel_id=row["channel_id"],
        thread_ts=row["thread_ts"],
        message_ts=row["message_ts"],
        binding_agent_id=row["binding_agent_id"],
        status=RunStatus(row["status"]),
        started_at=row["started_at"],
        ended_at=row["ended_at"],
        failure_summary=row["failure_summary"],
        answer=row["answer"],
        delivery_state=DeliveryState(row["delivery_state"]),
        delivery_error=row["delivery_error"],
        usage_json=row["usage_json"],
        slack_permalink=row["slack_permalink"],
        is_root=bool(row["is_root"]),
    )
