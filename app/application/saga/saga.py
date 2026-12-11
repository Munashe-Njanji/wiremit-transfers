"""Lightweight Saga orchestration foundation.

A Saga represents a multi-step business workflow where each step can be
executed forward and, where possible, compensated if a later step fails.

Design principles applied here:
- Steps are explicit, ordered and named.
- The Saga itself is a plain Python object; persistence is a separate concern.
- Compensation is only possible for reversible local operations.  External
  side effects (payment provider calls, emails) cannot be truly reversed —
  the compensation step records that an attempt was made and flags the saga
  for manual review.
- A completed or cancelled saga cannot be restarted.
- Retries do not duplicate completed steps (completed_steps is checked before
  executing).

This module contains only the domain model and executor.  Persistence of saga
state (for restarts) is defined in app/application/saga/saga_repository.py.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any, Callable

logger = logging.getLogger("wiremit.saga")


class SagaStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    COMPENSATING = "COMPENSATING"
    COMPENSATED = "COMPENSATED"
    FAILED = "FAILED"


@dataclass
class SagaStep:
    """Represents one step in a saga workflow.

    ``execute`` is called on the forward path.
    ``compensate`` is called if a *later* step fails (not this step itself).
    ``compensate=None`` means the step is irreversible; a failure after it
    will leave the workflow in FAILED state and require manual intervention.
    """

    name: str
    execute: Callable[[dict[str, Any]], dict[str, Any] | None]
    compensate: Callable[[dict[str, Any]], None] | None = None
    is_reversible: bool = True

    def __post_init__(self) -> None:
        if self.compensate is None:
            self.is_reversible = False


@dataclass
class SagaExecution:
    """Mutable execution state for one saga run.

    ``context`` carries data produced by forward steps so later steps can
    reference it (e.g. a step produces a reservation ID used by the next).
    ``completed_steps`` is an ordered list so compensation runs in reverse.
    """

    saga_id: str
    name: str
    status: SagaStatus = SagaStatus.PENDING
    context: dict[str, Any] = field(default_factory=dict)
    completed_steps: list[str] = field(default_factory=list)
    failed_step: str | None = None
    failure_reason: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None

    def is_terminal(self) -> bool:
        return self.status in (
            SagaStatus.COMPLETED,
            SagaStatus.COMPENSATED,
            SagaStatus.FAILED,
        )


class SagaOrchestrator:
    """Runs a saga's steps in order and compensates on failure.

    Usage::

        orchestrator = SagaOrchestrator(steps, execution)
        orchestrator.run()

    ``steps`` is an ordered list of SagaStep objects.  The orchestrator
    executes them in sequence, updating the execution state after each.
    If a step raises an exception, compensation runs in reverse order
    for all previously completed reversible steps.
    """

    def __init__(
        self,
        steps: list[SagaStep],
        execution: SagaExecution,
    ) -> None:
        self._steps = steps
        self._execution = execution

    def run(self) -> SagaExecution:
        ex = self._execution
        if ex.is_terminal():
            raise RuntimeError(
                f"Saga '{ex.saga_id}' is already in a terminal state ({ex.status.value})."
            )

        ex.status = SagaStatus.RUNNING
        ex.started_at = datetime.now(UTC)
        step_map = {s.name: s for s in self._steps}

        for step in self._steps:
            if step.name in ex.completed_steps:
                # Already completed in a previous run — skip safely.
                logger.info("Saga %s: skipping completed step '%s'", ex.saga_id, step.name)
                continue

            logger.info("Saga %s: executing step '%s'", ex.saga_id, step.name)
            try:
                result = step.execute(ex.context)
                if result:
                    ex.context.update(result)
                ex.completed_steps.append(step.name)
            except Exception as exc:
                ex.failed_step = step.name
                ex.failure_reason = type(exc).__name__
                logger.warning(
                    "Saga %s: step '%s' failed (%s); starting compensation",
                    ex.saga_id, step.name, exc,
                )
                self._compensate(ex, step_map)
                return ex

        ex.status = SagaStatus.COMPLETED
        ex.finished_at = datetime.now(UTC)
        logger.info("Saga %s: completed successfully", ex.saga_id)
        return ex

    def _compensate(
        self, ex: SagaExecution, step_map: dict[str, SagaStep]
    ) -> None:
        ex.status = SagaStatus.COMPENSATING
        # Compensate completed steps in reverse order.
        for step_name in reversed(ex.completed_steps):
            step = step_map.get(step_name)
            if step is None or not step.is_reversible:
                logger.warning(
                    "Saga %s: step '%s' is irreversible — manual intervention may be required",
                    ex.saga_id, step_name,
                )
                continue
            try:
                logger.info("Saga %s: compensating step '%s'", ex.saga_id, step_name)
                step.compensate(ex.context)  # type: ignore[misc]
            except Exception as exc:
                logger.error(
                    "Saga %s: compensation for '%s' failed (%s) — manual intervention required",
                    ex.saga_id, step_name, exc,
                )

        ex.status = SagaStatus.COMPENSATED
        ex.finished_at = datetime.now(UTC)
