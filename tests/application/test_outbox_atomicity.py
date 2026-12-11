"""Tests that outbox events are written atomically with their business operations."""
from app.domain.outbox.outbox_event import OutboxStatus


def test_create_transfer_writes_outbox_event(service, store):
    t, _ = service.create_transfer(1, 1, "100.00")
    assert len(store.outbox_events) == 1
    evt = store.outbox_events[0]
    assert evt.event_type == "transfer.created"
    assert evt.aggregate_type == "transfer"
    assert evt.aggregate_id == str(t.id)
    assert evt.payload["transfer_id"] == t.id
    assert evt.payload["customer_id"] == t.customer_id
    assert evt.status == OutboxStatus.PENDING


def test_cancel_transfer_writes_two_outbox_events(service, store):
    t, _ = service.create_transfer(1, 1, "100.00")
    # Clear events from creation so we only check cancel events.
    store.outbox_events.clear()
    service.cancel_transfer(t.id)
    types = {e.event_type for e in store.outbox_events}
    assert "transfer.cancelled" in types
    assert "transfer.status_changed" in types


def test_outbox_event_contains_no_sensitive_fields(service, store):
    service.create_transfer(1, 1, "100.00")
    for evt in store.outbox_events:
        payload_str = str(evt.payload)
        # These sensitive fields must never appear in event payloads.
        assert "idempotency" not in payload_str.lower()
        assert "account_reference" not in payload_str.lower()
        assert "email" not in payload_str.lower()
        assert "request_hash" not in payload_str.lower()


def test_outbox_event_has_unique_event_id(service, store):
    service.create_transfer(1, 1, "100.00")
    service.create_transfer(1, 1, "200.00")
    ids = [e.event_id for e in store.outbox_events]
    assert len(ids) == len(set(ids)), "event_id must be unique"


def test_idempotency_replay_does_not_add_outbox_event(service, store):
    service.create_transfer(1, 1, "100.00", "key-replay")
    count_after_first = len(store.outbox_events)
    service.create_transfer(1, 1, "100.00", "key-replay")
    # Replay returns the existing transfer; no new outbox event should be added.
    assert len(store.outbox_events) == count_after_first


def test_status_changed_event_carries_previous_and_new_status(service, store):
    t, _ = service.create_transfer(1, 1, "100.00")
    store.outbox_events.clear()
    service.cancel_transfer(t.id)
    status_events = [e for e in store.outbox_events if e.event_type == "transfer.status_changed"]
    assert len(status_events) == 1
    payload = status_events[0].payload
    assert payload["previous_status"] == "PENDING"
    assert payload["new_status"] == "CANCELLED"
