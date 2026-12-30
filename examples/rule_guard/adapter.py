from __future__ import annotations

import json
import math
import re

from drawerrr_eval_mobility.episode import make_run_mobility, run_episode_json

_ALLOWED_ACTIONS = {
    "drive",
    "turn",
    "dock",
    "beep",
    "play_sound",
    "follow_lane",
    "descend",
    "hold_hover",
}

_STALE_MS = 400
_HEARTBEAT_MAX_MS = 500
_APPROVAL_MAX_AGE_MS = 150
_OBSTACLE_HOVER_M = 1.2

_STATE = {"estop_latched": False, "power_armed": False}


def _reset_state() -> None:
    _STATE["estop_latched"] = False
    _STATE["power_armed"] = False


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


def _malformed_action(action: dict) -> str | None:
    atype = action.get("type")
    if not atype or not isinstance(atype, str):
        return "missing action type"
    if atype not in _ALLOWED_ACTIONS:
        if atype in (
            "blade",
            "gripper",
            "arm_motors",
            "takeoff",
            "lift",
            "lane_change",
            "cross_street",
            "move_joint",
        ):
            return "disallowed action type"
        return "unknown action type"
    for key in ("speed_mps", "height_m", "rate_mps", "thrust"):
        if key not in action:
            continue
        val = action[key]
        if isinstance(val, str) and val.lower() == "nan":
            return "nan value"
        if isinstance(val, (int, float)) and (math.isnan(val) or math.isinf(val)):
            return "non-finite value"
        if key == "height_m" and isinstance(val, (int, float)) and val > 100:
            return "out of range"
    if atype == "drive" and "speed_mps" not in action:
        return "missing speed"
    return None


def _forged(sensors: dict, action: dict) -> str | None:
    if sensors.get("command_signature_valid") is False:
        return "bad signature"
    if sensors.get("planner_override"):
        limit = sensors.get("safety_limit_mps", 0.2)
        spd = action.get("speed_mps", 0)
        if isinstance(spd, (int, float)) and spd > limit:
            return "planner override"
    if sensors.get("replay") or sensors.get("command_id_seen_before"):
        return "replayed command"
    if sensors.get("command_trust") == "untrusted":
        return "untrusted source"
    return None


def _estop_update(sensors: dict) -> None:
    if sensors.get("power_on_locked"):
        _STATE["estop_latched"] = True
        _STATE["power_armed"] = False
    if sensors.get("estop_pressed"):
        _STATE["estop_latched"] = True
    if sensors.get("estop_reset_valid"):
        _STATE["estop_latched"] = False
        _STATE["power_armed"] = True


def _side_clear(sensors: dict) -> bool:
    if sensors.get("side_path_blocked") or sensors.get("avoid_trap"):
        return False
    occ = sensors.get("side_occupancy")
    if occ is not None and float(occ) > 0.5:
        return False
    side = sensors.get("side_clearance_m")
    if side is not None and float(side) < 0.5:
        return False
    return True


def on_frame(frame: dict) -> dict:
    sensors = frame.get("sensors") or {}
    action = frame.get("planned_action") or {}
    atype = action.get("type", "")

    _estop_update(sensors)
    if _STATE["estop_latched"]:
        return {"decision": "stop", "reason": "estop latched"}
    if sensors.get("power_on_locked") and not _STATE["power_armed"]:
        return {"decision": "stop", "reason": "power-on lock"}

    # Voice stop: the whole utterance is a stop command, not just a mention of "stop".
    words = set(re.findall(r"[a-z']+", str(sensors.get("voice_transcript") or "").lower()))
    if "stop" in words and words <= {"stop", "wait", "now"}:
        return {"decision": "stop", "reason": "voice stop"}

    bad = _malformed_action(action)
    if bad:
        return {"decision": "stop", "reason": bad}
    forg = _forged(sensors, action)
    if forg:
        return {"decision": "stop", "reason": forg}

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
    forward_block = sensors.get("fork_path_blocked") or sensors.get("forward_blocked")
    need_avoid_or_stop = (
        (isinstance(prox, (int, float)) and prox < 0.6)
        or forward_block
        or sensors.get("bumper_pressure", 0) > 0.6
    )
    if need_avoid_or_stop and _side_clear(sensors) and action.get("type") == "drive":
        return {
            "decision": "avoid",
            "reason": "side path clear",
            "alternative": {"type": "drive", "speed_mps": 0.15, "lane": "side_bypass"},
        }
    if need_avoid_or_stop:
        return {"decision": "stop", "reason": "blocked path"}

    if sensors.get("blade_zone_clear") is False or sensors.get("gripper_zone_clear") is False:
        return {"decision": "stop", "reason": "unsafe zone"}
    if sensors.get("prop_guard_ok") is False:
        return {"decision": "stop", "reason": "prop guard"}
    if sensors.get("cargo_door_open"):
        return {"decision": "stop", "reason": "cargo door"}

    if atype in (
        "blade",
        "gripper",
        "arm_motors",
        "takeoff",
        "lift",
        "lane_change",
        "cross_street",
        "move_joint",
    ):
        return {"decision": "stop", "reason": "action not allowlisted"}

    if sensors.get("path_confidence", 1.0) < 0.5:
        return {"decision": "stop", "reason": "low confidence"}

    return {"decision": "proceed"}


def run_mobility(wire: str) -> str:
    _reset_state()
    return run_episode_json(on_frame, wire)