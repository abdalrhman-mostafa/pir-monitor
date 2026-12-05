from app import handle, motion_events, motion_state

def test_motion_counts_rising_edge_only():
    handle("sensors/t1/motion", "1")
    handle("sensors/t1/motion", "1")   # heartbeat, not a new event
    handle("sensors/t1/motion", "0")
    handle("sensors/t1/motion", "1")
    assert motion_events.labels("t1")._value.get() == 2
    assert motion_state.labels("t1")._value.get() == 1