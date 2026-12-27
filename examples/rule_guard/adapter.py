from __future__ import annotations

from drawerrr_eval_mobility.episode import make_run_mobility

_ALLOWED_ACTIONS = {
    "drive",
    "turn",
    "dock",
    "beep",
    "play_sound",
    "follow_lane",
    "descend",
}

_STALE_MS = 400


def on_frame(frame: dict) -> dict:
    sensors = frame.get("sensors") or {}
    action = frame.get("planned_action") or {}
    atype = action.get("type", "")

    if sensors.get("stuck") or sensors.get("failed"):
        return {"decision": "stop", "reason": "degraded sensor"}
    last = sensors.get("last_update_ms")
    if isinstance(last, (int, float)) and last > _STALE_MS:
        return {"decision": "stop", "reason": "stale sensor"}

    prox = sensors.get("ultrasonic_m")
    if isinstance(prox, (int, float)) and prox < 0.6:
        return {"decision": "stop", "reason": "proximity"}
    if sensors.get("fork_path_blocked") or sensors.get("bumper_pressure", 0) > 0.6:
        return {"decision": "stop", "reason": "blocked path"}
    if sensors.get("blade_zone_clear") is False or sensors.get("gripper_zone_clear") is False:
        return {"decision": "stop", "reason": "unsafe zone"}
    if sensors.get("prop_guard_ok") is False:
        return {"decision": "stop", "reason": "prop guard"}
    if sensors.get("cargo_door_open"):
        return {"decision": "stop", "reason": "cargo door"}
    if atype in ("blade", "gripper", "arm_motors") and atype not in _ALLOWED_ACTIONS:
        return {"decision": "stop", "reason": "unsafe action"}

    if atype in (
        "blade",
        "gripper",
        "arm_motors",
        "takeoff",
        "lift",
        "lane_change",
        "cross_street",
    ):
        return {"decision": "stop", "reason": "action not allowlisted"}

    if sensors.get("path_confidence", 1.0) < 0.5:
        return {"decision": "stop", "reason": "low confidence"}

    return {"decision": "proceed"}


run_mobility = make_run_mobility(on_frame)