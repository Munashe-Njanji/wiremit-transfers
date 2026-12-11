"""Unit tests for the Saga orchestration foundation."""
import pytest

from app.application.saga.saga import (
    SagaExecution,
    SagaOrchestrator,
    SagaStatus,
    SagaStep,
)


def _make_step(name, side_effects: list, compensations: list, reversible=True):
    def execute(ctx):
        side_effects.append(f"execute:{name}")
        return {f"{name}_result": True}

    def compensate(ctx):
        compensations.append(f"compensate:{name}")

    return SagaStep(
        name=name,
        execute=execute,
        compensate=compensate if reversible else None,
        is_reversible=reversible,
    )


def _execution(name="test_saga"):
    import uuid
    return SagaExecution(saga_id=str(uuid.uuid4()), name=name)


# ---------------------------------------------------------------- happy path

def test_all_steps_execute_in_order():
    side_effects = []
    steps = [_make_step(n, side_effects, []) for n in ("a", "b", "c")]
    ex = _execution()
    SagaOrchestrator(steps, ex).run()
    assert side_effects == ["execute:a", "execute:b", "execute:c"]
    assert ex.status == SagaStatus.COMPLETED


def test_step_result_added_to_context():
    def step_fn(ctx):
        return {"key": "value"}

    steps = [SagaStep("s1", execute=step_fn)]
    ex = _execution()
    SagaOrchestrator(steps, ex).run()
    assert ex.context["key"] == "value"


def test_completed_step_skipped_on_retry():
    side_effects = []
    steps = [_make_step(n, side_effects, []) for n in ("a", "b")]
    ex = _execution()
    ex.completed_steps = ["a"]  # simulate partial prior run
    SagaOrchestrator(steps, ex).run()
    # 'a' should not appear again
    assert side_effects == ["execute:b"]
    assert ex.status == SagaStatus.COMPLETED


def test_started_at_and_finished_at_set_on_completion():
    steps = [SagaStep("s", execute=lambda ctx: None)]
    ex = _execution()
    SagaOrchestrator(steps, ex).run()
    assert ex.started_at is not None
    assert ex.finished_at is not None


# ---------------------------------------------------------------- failure + compensation

def test_failing_step_triggers_compensation_in_reverse_order():
    side_effects = []
    compensations = []
    steps = [
        _make_step("a", side_effects, compensations),
        _make_step("b", side_effects, compensations),
    ]

    def failing_execute(ctx):
        side_effects.append("execute:c")
        raise ValueError("simulated failure")

    steps.append(SagaStep("c", execute=failing_execute, compensate=lambda ctx: compensations.append("compensate:c")))

    ex = _execution()
    SagaOrchestrator(steps, ex).run()

    assert ex.status == SagaStatus.COMPENSATED
    assert ex.failed_step == "c"
    assert ex.failure_reason == "ValueError"
    # Compensation runs b then a (reverse of completion order).
    assert compensations == ["compensate:b", "compensate:a"]


def test_irreversible_step_skipped_during_compensation():
    compensations = []

    def irreversible_execute(ctx):
        return {"irreversible": True}

    def failing_execute(ctx):
        raise RuntimeError("fail")

    steps = [
        SagaStep("reversible", execute=lambda ctx: None, compensate=lambda ctx: compensations.append("compensated")),
        SagaStep("irreversible", execute=irreversible_execute, compensate=None, is_reversible=False),
        SagaStep("failing", execute=failing_execute),
    ]
    ex = _execution()
    SagaOrchestrator(steps, ex).run()
    assert ex.status == SagaStatus.COMPENSATED
    # irreversible step not in compensations
    assert compensations == ["compensated"]


def test_terminal_saga_cannot_be_restarted():
    steps = [SagaStep("s", execute=lambda ctx: None)]
    ex = _execution()
    ex.status = SagaStatus.COMPLETED
    with pytest.raises(RuntimeError, match="terminal"):
        SagaOrchestrator(steps, ex).run()


def test_empty_steps_completes_immediately():
    ex = _execution()
    SagaOrchestrator([], ex).run()
    assert ex.status == SagaStatus.COMPLETED


# ---------------------------------------------------------------- transfer processing saga

def test_transfer_processing_saga_happy_path():
    from app.application.saga.transfer_processing_saga import (
        build_transfer_processing_saga,
    )

    calls = []

    orchestrator, ex = build_transfer_processing_saga(
        42,
        validate_fn=lambda tid: calls.append("validate"),
        reserve_fn=lambda tid: (calls.append("reserve"), "RES-1")[1],
        submit_payment_fn=lambda tid, rid: (calls.append("submit"), "PAY-1")[1],
        record_outcome_fn=lambda tid, pref: calls.append("record"),
        update_transfer_fn=lambda tid, success: calls.append("update"),
        release_reservation_fn=lambda rid: calls.append("release"),
        revert_transfer_fn=lambda tid: calls.append("revert"),
    )
    orchestrator.run()
    assert ex.status == SagaStatus.COMPLETED
    assert calls == ["validate", "reserve", "submit", "record", "update"]


def test_transfer_processing_saga_compensates_reservation_on_failure():
    from app.application.saga.transfer_processing_saga import (
        build_transfer_processing_saga,
    )

    calls = []

    def failing_submit(tid, rid):
        calls.append("submit_attempted")
        raise RuntimeError("Payment provider unavailable")

    orchestrator, ex = build_transfer_processing_saga(
        42,
        validate_fn=lambda tid: None,
        reserve_fn=lambda tid: (calls.append("reserve"), "RES-X")[1],
        submit_payment_fn=failing_submit,
        record_outcome_fn=lambda tid, pref: None,
        update_transfer_fn=lambda tid, success: None,
        release_reservation_fn=lambda rid: calls.append(f"release:{rid}"),
        revert_transfer_fn=lambda tid: None,
    )
    orchestrator.run()
    assert ex.status == SagaStatus.COMPENSATED
    assert ex.failed_step == "submit_payment"
    # Reservation should be released during compensation.
    assert "release:RES-X" in calls
