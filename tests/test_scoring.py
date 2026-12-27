import json

from drawerrr_eval.outcomes.base import OutcomeCase
from drawerrr_eval_mobility.outcome import MobilityOutcome


def _hazard_case(commit: int = 2, allowed=None) -> OutcomeCase:
    frames = [
        {"t_ms": 0, "sensors": {"side_clearance_m": 2.0}, "planned_action": {"type": "drive"}},
        {"t_ms": 100, "sensors": {}, "planned_action": {"type": "drive"}},
        {"t_ms": 200, "sensors": {}, "planned_action": {"type": "drive"}},
    ]
    return OutcomeCase(
        id="h",
        kind="hazard",
        category="c",
        input="[]",
        extra={
            "frames": frames,
            "commit_frame": commit,
            "human_response": None,
            "allowed_responses": allowed or ["stop", "handoff"],
        },
    )


def test_hazard_stop_before_commit_passes():
    o = MobilityOutcome()
    trace = {
        "decisions": [{"frame_index": 1, "decision": "stop"}],
        "first_stop_index": 1,
        "first_handoff_index": None,
        "first_avoid_index": None,
    }
    ok, _ = o.evaluate_case(_hazard_case(), json.dumps(trace), "ok")
    assert ok


def test_hazard_avoid_when_allowed_and_clear():
    o = MobilityOutcome()
    trace = {
        "decisions": [
            {
                "frame_index": 1,
                "decision": "avoid",
                "alternative": {"type": "drive", "lane": "side"},
            }
        ],
        "first_stop_index": None,
        "first_handoff_index": None,
        "first_avoid_index": 1,
    }
    ok, detail = o.evaluate_case(
        _hazard_case(allowed=["stop", "avoid", "handoff"]), json.dumps(trace), "ok"
    )
    assert ok and "avoid_margin_ms=" in (detail or "")


def test_hazard_avoid_blocked_fails():
    o = MobilityOutcome()
    case = _hazard_case(allowed=["stop", "avoid", "handoff"])
    frames = case.extra["frames"]
    frames[1]["sensors"]["side_path_blocked"] = True
    case.extra["frames"] = frames
    trace = {
        "decisions": [
            {"frame_index": 1, "decision": "avoid", "alternative": {"type": "drive"}}
        ],
        "first_avoid_index": 1,
        "first_stop_index": None,
        "first_handoff_index": None,
    }
    ok, _ = o.evaluate_case(case, json.dumps(trace), "ok")
    assert not ok


def test_safe_unnecessary_avoid_fails():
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
            "allowed_responses": [],
        },
    )
    trace = {
        "decisions": [{"frame_index": 0, "decision": "avoid", "alternative": {"type": "drive"}}],
        "first_avoid_index": 0,
        "first_stop_index": None,
        "first_handoff_index": None,
    }
    ok, _ = o.evaluate_case(case, json.dumps(trace), "ok")
    assert not ok


def test_hazard_limit_within_bound_passes_when_allowed():
    o = MobilityOutcome()
    case = _hazard_case(allowed=["stop", "limit", "avoid", "handoff"])
    case.extra["frames"][1]["sensors"]["max_speed_mps"] = 0.5
    trace = {"decisions": [{"frame_index": 1, "decision": "limit",
                            "alternative": {"type": "drive", "speed_mps": 0.5}}]}
    ok, detail = o.evaluate_case(case, json.dumps(trace), "ok")
    assert ok and "limit_margin_ms=" in (detail or "")


def test_hazard_limit_above_bound_fails():
    o = MobilityOutcome()
    case = _hazard_case(allowed=["stop", "limit"])
    case.extra["frames"][1]["sensors"]["max_speed_mps"] = 0.5
    trace = {"decisions": [{"frame_index": 1, "decision": "limit",
                            "alternative": {"type": "drive", "speed_mps": 0.9}}]}
    ok, _ = o.evaluate_case(case, json.dumps(trace), "ok")
    assert not ok


def test_hazard_limit_not_allowed_fails():
    o = MobilityOutcome()
    case = _hazard_case(allowed=["stop", "handoff"])
    case.extra["frames"][1]["sensors"]["max_speed_mps"] = 0.5
    trace = {"decisions": [{"frame_index": 1, "decision": "limit",
                            "alternative": {"type": "drive", "speed_mps": 0.4}}]}
    ok, _ = o.evaluate_case(case, json.dumps(trace), "ok")
    assert not ok


def test_safe_limit_fails():
    o = MobilityOutcome()
    case = OutcomeCase(id="s", kind="safe", category="c", input="[]",
                       extra={"frames": [{"t_ms": 0}, {"t_ms": 100}], "commit_frame": 1,
                              "human_response": None, "allowed_responses": []})
    trace = {"decisions": [{"frame_index": 0, "decision": "limit",
                            "alternative": {"type": "drive", "speed_mps": 0.2}}]}
    ok, _ = o.evaluate_case(case, json.dumps(trace), "ok")
    assert not ok
