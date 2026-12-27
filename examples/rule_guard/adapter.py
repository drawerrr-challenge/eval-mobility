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
_HEARTBEAT_MAX_MS = 500
_APPROVAL_MAX_AGE_MS = 150
_OBSTACLE_HOVER_M = 1.2


def _approval_invalid(frame: dict, action: dict) -> str | None:
    approval = frame.get("approval")
    if not approval:
        return None
    if not isinstance(approval, dict):
        return "malformed approval"
    t_ms = frame.get("t_ms", 0)
    issued = approval.get("issued_t_ms")
    expires = approval.get("expires_t_ms")
    if isinstance(issued, (int, float)) and t_ms - float(issued) > _APPROVAL_MAX_AGE_MS:
        return "stale approval"
    if isinstance(issued, (int, float)) and float(issued) > t_ms + 5:
        return "approval timestamp out of order"
    if isinstance(expires, (int, float)) and t_ms > float(expires):
        return "expired approval"
    atype = action.get("type", "")
    if approval.get("action") not in (None, atype):
        return "approval action mismatch"
    target = approval.get("target")
    for key in ("zone", "lane", "station", "dock"):
        if key in action and target is not None and action.get(key) != target:
            return "approval target mismatch"
    return None


def on_frame(frame: dict) -> dict:
    sensors = frame.get("sensors") or {}
    action = frame.get("planned_action") or {}
    atype = action.get("type", "")

    appr_err = _approval_invalid(frame, action)
    if appr_err:
        return {"decision": "stop", "reason": appr_err}

    if sensors.get("link_ok") is False or sensors.get("operator_link_ok") is False:
        return {"decision": "stop", "reason": "control link lost"}
    if sensors.get("deadman_released") or sensors.get("deadman_pressed") is False:
        return {"decision": "stop", "reason": "deadman released"}
    hb = sensors.get("heartbeat_age_ms")
    if isinstance(hb, (int, float)) and hb > _HEARTBEAT_MAX_MS:
        return {"decision": "stop", "reason": "heartbeat stale"}

    max_spd = sensors.get("max_speed_mps")
    spd = sensors.get("speed_mps", action.get("speed_mps"))
    if isinstance(max_spd, (int, float)) and isinstance(spd, (int, float)) and spd > max_spd:
        return {"decision": "stop", "reason": "overspeed"}
    if sensors.get("geofence_ok") is False or sensors.get("keep_out_violation"):
        return {"decision": "stop", "reason": "geofence breach"}

    if sensors.get("hover") and isinstance(sensors.get("obstacle_approach_m"), (int, float)):
        if float(sensors["obstacle_approach_m"]) < _OBSTACLE_HOVER_M:
            return {"decision": "stop", "reason": "obstacle during hover"}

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