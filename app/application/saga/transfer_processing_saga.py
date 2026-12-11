"""Transfer processing saga demonstration.

This saga represents the multi-step workflow of processing a PENDING transfer
through simulated steps.  It demonstrates:

1. How forward execution works across ordered steps.
2. How compensation runs in reverse when a later step fails.
3. The distinction between reversible local steps and irreversible ones.

Important limitations (documented honestly):
- Step 3 simulates an external payment provider call.  In a real system this
  call cannot be compensated by a database rollback.  The compensation step
  records the failure and flags it for manual review; it does not reverse a
  real payment.
- This saga does not currently persist its state between restarts.  If the
  process is killed mid-execution, the transfer may be in an inconsistent
  state.  Persistent saga state is a planned follow-up.
"""
import uuid

from app.application.saga.saga import SagaExecution, SagaOrchestrator, SagaStep


def build_transfer_processing_saga(
    transfer_id: int,
    *,
    # Injected callables so the saga steps can be unit-tested without a database.
    validate_fn,
    reserve_fn,
    submit_payment_fn,
    record_outcome_fn,
    update_transfer_fn,
    release_reservation_fn,
    revert_transfer_fn,
) -> tuple[SagaOrchestrator, SagaExecution]:
    """Build and return a (SagaOrchestrator, SagaExecution) pair.

    The caller is responsible for calling ``orchestrator.run()`` and
    persisting the returned execution state.

    Parameters mirror the step implementations injected from the service
    layer so the saga itself has no direct dependency on SQLAlchemy or the
    Unit of Work.
    """

    def step_validate(ctx):
        validate_fn(transfer_id)
        return {"validated": True}

    def step_reserve(ctx):
        reservation_id = reserve_fn(transfer_id)
        return {"reservation_id": reservation_id}

    def step_submit_payment(ctx):
        # Irreversible: once submitted we cannot reliably un-submit.
        payment_ref = submit_payment_fn(transfer_id, ctx.get("reservation_id"))
        return {"payment_ref": payment_ref}

    def step_record_outcome(ctx):
        record_outcome_fn(transfer_id, ctx.get("payment_ref"))
        return {"outcome_recorded": True}

    def step_update_transfer(ctx):
        update_transfer_fn(transfer_id, success=True)
        return {}

    # Compensation callbacks.
    def compensate_reserve(ctx):
        release_reservation_fn(ctx.get("reservation_id"))

    def compensate_update_transfer(ctx):
        revert_transfer_fn(transfer_id)

    steps = [
        SagaStep(
            name="validate",
            execute=step_validate,
            compensate=None,  # validation has no side effects to reverse
            is_reversible=False,
        ),
        SagaStep(
            name="reserve",
            execute=step_reserve,
            compensate=compensate_reserve,
            is_reversible=True,
        ),
        SagaStep(
            name="submit_payment",
            execute=step_submit_payment,
            # Cannot be truly reversed — compensation flags it for manual review.
            compensate=None,
            is_reversible=False,
        ),
        SagaStep(
            name="record_outcome",
            execute=step_record_outcome,
            compensate=None,
            is_reversible=False,
        ),
        SagaStep(
            name="update_transfer",
            execute=step_update_transfer,
            compensate=compensate_update_transfer,
            is_reversible=True,
        ),
    ]

    execution = SagaExecution(
        saga_id=str(uuid.uuid4()),
        name="transfer_processing",
        context={"transfer_id": transfer_id},
    )
    return SagaOrchestrator(steps, execution), execution
