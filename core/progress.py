"""Best-effort progress event recording for the dashboard timeline."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass

from storage import DeliveryState, ProgressEventKind, Storage

logger = logging.getLogger(__name__)


@dataclass
class ProgressRecorder:
    """Records safe progress metadata; failures never affect execution."""

    storage: Storage

    def tool_started(
        self,
        *,
        run_id: str,
        root_run_id: str,
        tool_id: str,
        invocation_id: str,
    ) -> None:
        self._insert(
            run_id=run_id,
            root_run_id=root_run_id,
            kind=ProgressEventKind.TOOL_STARTED,
            tool_id=tool_id,
            invocation_id=invocation_id,
        )

    def tool_completed(
        self,
        *,
        run_id: str,
        root_run_id: str,
        tool_id: str,
        invocation_id: str,
    ) -> None:
        self._insert(
            run_id=run_id,
            root_run_id=root_run_id,
            kind=ProgressEventKind.TOOL_COMPLETED,
            tool_id=tool_id,
            invocation_id=invocation_id,
            outcome="success",
        )

    def tool_failed(
        self,
        *,
        run_id: str,
        root_run_id: str,
        tool_id: str,
        invocation_id: str | None,
        outcome: str,
    ) -> None:
        safe_outcome = _safe_outcome(outcome)
        self._insert(
            run_id=run_id,
            root_run_id=root_run_id,
            kind=ProgressEventKind.TOOL_FAILED,
            tool_id=tool_id,
            invocation_id=invocation_id or str(uuid.uuid4()),
            outcome=safe_outcome,
        )

    def delivery_changed(
        self,
        *,
        run_id: str,
        root_run_id: str,
        state: DeliveryState,
        error: str | None = None,
    ) -> None:
        self._insert(
            run_id=run_id,
            root_run_id=root_run_id,
            kind=ProgressEventKind.DELIVERY_CHANGED,
            delivery_state=state.value,
            delivery_error=_safe_outcome(error) if error else None,
        )

    def _insert(
        self,
        *,
        run_id: str,
        root_run_id: str,
        kind: ProgressEventKind,
        tool_id: str | None = None,
        invocation_id: str | None = None,
        outcome: str | None = None,
        delivery_state: str | None = None,
        delivery_error: str | None = None,
    ) -> None:
        try:
            self.storage.insert_progress_event(
                run_id=run_id,
                root_run_id=root_run_id,
                kind=kind,
                tool_id=tool_id,
                invocation_id=invocation_id,
                outcome=outcome,
                delivery_state=delivery_state,
                delivery_error=delivery_error,
            )
        except Exception as exc:  # noqa: BLE001 — recording must not affect execution
            logger.warning("Progress event write failed (%s)", type(exc).__name__)


def _safe_outcome(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        return "error"
    if len(cleaned) > 120:
        cleaned = cleaned[:120]
    return cleaned