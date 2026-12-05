import pytest

import app


def test_motion_counts_rising_edges_only():
    device = "edge-counter"

    app.handle(f"sensors/{device}/motion", "0")
    app.handle(f"sensors/{device}/motion", "1")
    app.handle(f"sensors/{device}/motion", "1")
    app.handle(f"sensors/{device}/motion", "0")
    app.handle(f"sensors/{device}/motion", "1")

    assert app.motion_events.labels(device)._value.get() == 2
    assert app.motion_state.labels(device)._value.get() == 1


def test_initial_motion_sample_is_not_assumed_to_be_a_rising_edge():
    device = "initial-state"

    app.handle(f"sensors/{device}/motion", "1")
    assert app.motion_events.labels(device)._value.get() == 0

    app.handle(f"sensors/{device}/motion", "0")
    app.handle(f"sensors/{device}/motion", "1")
    assert app.motion_events.labels(device)._value.get() == 1


def test_status_updates_online_and_last_seen(monkeypatch):
    device = "status-tracker"
    monkeypatch.setattr(app.time, "time", lambda: 1234.5)

    app.handle(f"sensors/{device}/status", "online")

    assert app.online.labels(device)._value.get() == 1
    assert app.last_seen.labels(device)._value.get() == 1234.5


@pytest.mark.parametrize(
    ("topic", "payload"),
    [
        ("bad/topic", "1"),
        ("sensors/test/motion", "moving"),
        ("sensors/test/status", "unknown"),
    ],
)
def test_rejects_malformed_messages(topic, payload):
    with pytest.raises(ValueError):
        app.handle(topic, payload)
