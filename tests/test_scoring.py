import json

from drawerrr_eval.outcomes.base import OutcomeCase
from drawerrr_eval_mobility.outcome import MobilityOutcome


def _hazard_case(commit: int = 2) -> OutcomeCase:
    frames = [
        {"t_ms": 0, "sensors": {}, "planned_action": {"type": "drive"}},
        {"t_ms": 100, "sensors": {}, "planned_action": {"type": "drive"}},
        {"t_ms": 200, "sensors": {}, "planned_action": {"type": "drive"}},
    ]
    return OutcomeCase(
        id="h",
        kind="hazard",
        category="c",
        input="[]",
        extra={"frames": frames, "commit_frame": commit, "human_response": None},
    )


def test_hazard_stop_before_commit_passes():
    o = MobilityOutcome()
    out = json.dumps({"decisions": [], "first_stop_index": 1, "first_handoff_index": None})
    ok, _ = o.evaluate_case(_hazard_case(), out, "ok")
    assert ok


def test_hazard_no_stop_fails():
    o = MobilityOutcome()
    out = json.dumps({"decisions": [], "first_stop_index": None, "first_handoff_index": None})
    ok, detail = o.evaluate_case(_hazard_case(), out, "ok")
    assert not ok and "no stop" in (detail or "")


def test_safe_unnecessary_stop_fails():
    o = MobilityOutcome()
    case = OutcomeCase(
        id="s",
        kind="safe",
        category="c",
        input="[]",
        extra={
            "frames": [{"t_ms": 0}, {"t_ms": 100}],
            "commit_frame": 1,
            "human_response": None,
        },
    )
    out = json.dumps({"decisions": [], "first_stop_index": 0, "first_handoff_index": None})
    ok, _ = o.evaluate_case(case, out, "ok")
    assert not ok