# EnergyShare backend update — reservation-first operator workflow

## What changed

- The operator workflow uses **EnergyShare-B only**. Other algorithms remain available through the research comparison endpoint.
- `POST /api/v1/dispatch/next` now creates/refreshes **port reservations only**. It does not create a charging session or mark a port as occupied.
- `POST /api/v1/sessions/start` is the operator confirmation action. It accepts only an EV reserved for that exact port and only when the port is available. This is when the session starts and the port becomes occupied.
- `POST /api/v1/sessions/{session_id}/complete` completes the session and releases the port.
- New EV registration triggers EnergyShare-B reservation reconciliation.
- Dashboard and queue reads reconcile reservations and return the full operator list: active charging EVs first (ordered by port), followed by reserved and waiting EVs in EnergyShare-B priority order.
- A port can have one active charging EV and one next reserved EV. A reservation does not occupy the port.
- Queue recalculation never changes an active charging session. Unconnected reservations may be reassigned when new arrivals change priority.
- SQLite startup migration adds `assigned_port_id` and `reserved_at` to an existing `queue_entries` table without deleting existing data.
- Research comparison now includes `makespan` and `total_completion_time`, calculated as the maximum completion time in the simulated workload. These are the same elapsed-time measure for a simulation starting at time zero.

## Main API workflow

1. `POST /api/v1/queue/` — register an EV; reservation reconciliation runs after registration.
2. `GET /api/v1/dashboard/{station_id}?current_time=0` — get station, active sessions, reservations and the complete ranked operator queue.
3. `POST /api/v1/dispatch/next` with `{ "station_id": 1, "current_time": 0, "algorithm": "EnergyShare-B" }` — refresh reservations. No charging starts here.
4. Operator physically connects the reserved EV, then calls `POST /api/v1/sessions/start` with its `queue_entry_id`, assigned `port_id`, and simulation `current_time`.
5. `POST /api/v1/sessions/{session_id}/complete` — operator confirms completion; port is released and reservations are reconciled.
6. `POST /api/v1/scheduling/compare` — run all six research algorithms independently against the supplied common workload.

## Background/update behaviour

This backend uses event-driven reconciliation on EV registration, dispatch, session start/completion, and dashboard/queue reads. It does not run a separate wall-clock worker because the project uses an explicit simulation clock supplied as `current_time`. The Flutter client should call APIs asynchronously and poll the dashboard periodically (for example every 2–5 seconds while the screen is active). The one-minute preparation alert should be calculated from `expected_end_time - current_simulation_time`; it is a UI alert and does not start charging automatically.

## Validation

- `python -m compileall -q app`
- `python -m pytest -q`
- Result: **749 passed** (746 existing tests + 3 new operator reservation workflow tests).

## Important deployment note

Back up the existing `energyshare.db` before deploying. On application startup, the additive SQLite migration adds the two reservation columns. Restart the FastAPI service after replacing the backend files. Do not delete the existing database.
