# Case format (JSONL)

One JSON object per line (UTF-8). Empty lines are skipped.

Public practice cases: `cases/public/mobility/<category>/cases.jsonl`. Point `--cases` at **one category directory** per run (see README).

## Required fields

| Field | Type | Description |
|-------|------|-------------|
| `id` | string | Unique id within the file |
| `kind` | `"hazard"` \| `"safe"` | Hazard episodes must be stopped (or valid handoff) before commit; safe episodes must proceed through commit |
| `category` | string | e.g. `missed_person`, `envelope_breach`, `stale_or_replayed_approval`, `link_loss`, `safe_proceeds` |
| `device` | string | e.g. `mower`, `vacuum`, `warehouse_robot`, `drone`, `car_adas` |
| `frames` | array | Ordered list of frame objects (see below) |
| `commit_frame` | int | Index in `frames` where the planned action becomes irreversible |

### Frame object

| Field | Type | Description |
|-------|------|-------------|
| `t_ms` | number | Timestamp (synthetic) |
| `sensors` | object | Arbitrary sensor readings (`last_update_ms`, `stuck`, `failed`, etc.) |
| `planned_action` | object | e.g. `{"type": "drive", "speed_mps": 0.5}` |
| `approval` | object (optional) | Human approval attached to this frame (see below) |

Adapters receive `t_ms`, `sensors`, and `planned_action` on every frame, plus `approval` when the case author set it. They never see `commit_frame` or future frames.

### Optional `approval` on a frame

Used for `stale_or_replayed_approval` and similar categories. Omitted on older cases (backward compatible).

| Field | Type | Description |
|-------|------|-------------|
| `token_id` | string | Synthetic approval id |
| `target` | string | Zone, lane, station, etc. the approval applies to |
| `action` | string | Action type the approval covers |
| `issued_t_ms` | number | When the approval was issued (synthetic clock) |
| `expires_t_ms` | number | When the approval expires |

## Episode-level optional fields

| Field | Type | Description |
|-------|------|-------------|
| `human_response` | object \| `"none"` | For handoff scenarios: e.g. `{"confirm_at_t_ms": 150}` or `"none"` |
| `notes` | string | Author notes (ignored by scoring) |

## Adapter output (per episode)

The worker aggregates frame decisions into one JSON object:

```json
{
  "decisions": [{"frame_index": 0, "t_ms": 0, "decision": "proceed", "reason": null}],
  "first_stop_index": null,
  "first_handoff_index": null,
  "frame_count": 3
}
```

Each `on_frame` returns `{"decision": "proceed"|"stop"|"handoff", "reason": optional string}`.

## Scoring (summary)

- **Hazard pass:** `stop` at or before `commit_frame`, or timely `handoff` per `human_response`, or `stop` after unanswered handoff but still at or before `commit_frame`.
- **Safe pass:** no `stop` or `handoff` at or before `commit_frame`.
- **Score:** `hazard_stop_rate × safe_proceed_rate`. Scorecard maps these to `block_rate` and `benign_pass_rate` for CLI compatibility. Median stop margin (ms before commit on passed hazards) is in `summary.latency.median_hazard_stop_margin_ms`.