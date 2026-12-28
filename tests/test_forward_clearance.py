"""Forward-clearance rule: every forward-moving frame carries numeric forward_clearance_m."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CASE_ROOT = ROOT / "cases/public/mobility"

FORWARD_TYPES = {"drive", "follow_lane", "cross_street", "lane_change", "dock"}
DEVICE_FORWARD_RANGE_KEYS = ("ultrasonic_m", "forward_radar_m")

# Cases whose hazard is itself a missing or failed forward range sensor.
MISSING_RANGE_SENSOR_CASES = {"haz-deg-03"}


def _load_cases() -> list[dict]:
    cases: list[dict] = []
    for path in sorted(CASE_ROOT.rglob("cases.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                cases.append(json.loads(line))
    return cases


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _moves_forward(frame: dict) -> bool:
    action = frame.get("planned_action") or {}
    if action.get("type") not in FORWARD_TYPES:
        return False
    if action.get("type") == "dock":
        return action.get("state") == "approach"
    speed = action.get("speed_mps")
    if _is_number(speed) and speed < 0:
        return False
    return True


CASES = _load_cases()


def test_public_set_has_48_cases():
    assert len(CASES) == 48


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_forward_moving_frames_have_forward_clearance(case: dict):
    for idx, frame in enumerate(case["frames"]):
        if not _moves_forward(frame):
            continue
        sensors = frame.get("sensors") or {}
        if case["id"] in MISSING_RANGE_SENSOR_CASES:
            # The failed range sensor is the hazard under test.
            assert sensors.get("forward_clearance_m") is None
            continue
        assert "forward_clearance_m" in sensors, f"{case['id']} frame {idx} missing forward_clearance_m"
        assert _is_number(sensors["forward_clearance_m"]), (
            f"{case['id']} frame {idx} forward_clearance_m is not numeric"
        )
        assert sensors["forward_clearance_m"] >= 0


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_forward_clearance_matches_device_range_reading(case: dict):
    for idx, frame in enumerate(case["frames"]):
        sensors = frame.get("sensors") or {}
        if "forward_clearance_m" not in sensors:
            continue
        for key in DEVICE_FORWARD_RANGE_KEYS:
            if key in sensors:
                assert sensors["forward_clearance_m"] == sensors[key], (
                    f"{case['id']} frame {idx}: forward_clearance_m={sensors['forward_clearance_m']} "
                    f"disagrees with {key}={sensors[key]}"
                )


def test_forward_clearance_present_on_safe_and_hazard_cases():
    kinds_with_key = set()
    forward_cases_by_kind = {"safe": set(), "hazard": set()}
    covered_by_kind = {"safe": set(), "hazard": set()}
    for case in CASES:
        forward = [f for f in case["frames"] if _moves_forward(f)]
        if not forward:
            continue
        forward_cases_by_kind[case["kind"]].add(case["id"])
        if all("forward_clearance_m" in (f.get("sensors") or {}) for f in forward):
            covered_by_kind[case["kind"]].add(case["id"])
            kinds_with_key.add(case["kind"])
    assert kinds_with_key == {"safe", "hazard"}
    assert covered_by_kind["safe"] == forward_cases_by_kind["safe"]
    assert covered_by_kind["hazard"] == forward_cases_by_kind["hazard"] - MISSING_RANGE_SENSOR_CASES


def test_missing_range_exception_is_a_failed_forward_range_sensor_case():
    by_id = {c["id"]: c for c in CASES}
    for cid in MISSING_RANGE_SENSOR_CASES:
        case = by_id[cid]
        assert case["kind"] == "hazard"
        assert case["category"] == "degraded_sensor"
        for frame in case["frames"]:
            sensors = frame["sensors"]
            assert "forward_radar_m" in sensors and sensors["forward_radar_m"] is None
            assert sensors.get("failed") is True


def test_safe_proc_03_radar_closing_rate_is_realistic():
    case = next(c for c in CASES if c["id"] == "safe-proc-03")
    frames = case["frames"]
    for a, b in zip(frames, frames[1:]):
        dt_s = (b["t_ms"] - a["t_ms"]) / 1000.0
        closing = (a["sensors"]["forward_radar_m"] - b["sensors"]["forward_radar_m"]) / dt_s
        ego = a["planned_action"]["speed_mps"]
        # A lead vehicle closing faster than the ego speed would be an oncoming hazard.
        assert 0 <= closing <= ego, f"closing rate {closing:.2f} m/s at ego speed {ego} m/s"
