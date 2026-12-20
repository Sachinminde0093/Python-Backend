"""Operational queue ranking and port reservation management.

Reservations are not charging sessions. Active sessions are never changed by
queue recalculation. At most one unconnected EV is reserved per port.
"""
from sqlalchemy.orm import Session, joinedload

from app.models.ev import QueueEntry
from app.models.station import ChargingPort
from app.services.scheduler import (
    EVRequest, SchedulingAlgorithm, select_next_vehicle,
    calculate_energyshare_priority,
)


def _as_request(entry: QueueEntry) -> EVRequest:
    return EVRequest(
        id=f"EV{entry.id}", model=entry.vehicle.model,
        arrival_time=entry.arrival_time,
        charging_duration=entry.charging_duration,
        deadline=entry.deadline,
        requested_energy_kwh=entry.requested_energy_kwh,
    )


def rank_waiting_entries(db: Session, station_id: int, current_time: float):
    entries = (db.query(QueueEntry)
        .options(joinedload(QueueEntry.vehicle))
        .filter(QueueEntry.station_id == station_id,
                QueueEntry.status.in_(["waiting", "reserved"]),
                QueueEntry.arrival_time <= current_time + 1e-9)
        .all())
    remaining = list(entries)
    ranked = []
    while remaining:
        requests = [_as_request(entry) for entry in remaining]
        selected, safeguard = select_next_vehicle(
            requests, current_time, SchedulingAlgorithm.ENERGYSHARE_B
        )
        entry = next(item for item in remaining if f"EV{item.id}" == selected.id)
        scores = calculate_energyshare_priority(selected, current_time)
        ranked.append((entry, scores, bool(safeguard)))
        remaining.remove(entry)
    return ranked


def refresh_reservations(db: Session, station_id: int, current_time: float):
    """Rebuild unconnected reservations in EnergyShare-B order.

    Port status remains available/charging; a reservation is represented on
    QueueEntry.assigned_port_id and does not occupy a port.
    """
    ports = (db.query(ChargingPort)
        .filter(ChargingPort.station_id == station_id,
                ChargingPort.status != "maintenance")
        .order_by(ChargingPort.port_number.asc()).all())

    # Clear only reservations. Never touch entries with active sessions.
    reserved = (db.query(QueueEntry)
        .filter(QueueEntry.station_id == station_id, QueueEntry.status == "reserved")
        .all())
    for entry in reserved:
        entry.status = "waiting"
        entry.assigned_port_id = None
        entry.reserved_at = None

    ranked = rank_waiting_entries(db, station_id, current_time)
    available_candidates = [entry for entry, _, _ in ranked]

    # Each physical port may have one next vehicle, including while another
    # EV is actively charging on that port.
    assignments = []
    for port in ports:
        if not available_candidates:
            break
        entry = available_candidates.pop(0)
        entry.status = "reserved"
        entry.assigned_port_id = port.id
        entry.reserved_at = current_time
        assignments.append((port, entry))

    db.flush()
    return assignments


def build_operator_queue(db: Session, station_id: int, current_time: float):
    """Return active charging vehicles first, followed by EnergyShare-B order."""
    from app.models.session import ChargingSession

    active_sessions = (db.query(ChargingSession)
        .filter(ChargingSession.station_id == station_id, ChargingSession.status == "charging")
        .order_by(ChargingSession.port_id.asc()).all())
    active_rows = []
    port_number_by_id = {port.id: port.port_number for port in db.query(ChargingPort).filter(ChargingPort.station_id == station_id).all()}
    for session in active_sessions:
        entry = (db.query(QueueEntry).options(joinedload(QueueEntry.vehicle))
            .filter(QueueEntry.id == session.queue_entry_id).first())
        if entry is None:
            continue
        request = _as_request(entry)
        scores = calculate_energyshare_priority(request, current_time)
        active_rows.append({
            "queue_entry_id": entry.id, "vehicle_id": entry.vehicle_id,
            "vehicle_identifier": entry.vehicle.vehicle_identifier, "model": entry.vehicle.model,
            "battery_percent": entry.vehicle.battery_percent,
            "requested_energy_kwh": entry.requested_energy_kwh,
            "charging_duration": entry.charging_duration, "arrival_time": entry.arrival_time,
            "deadline": entry.deadline, "waiting_time": max(0, session.start_time-entry.arrival_time),
            "status": "charging", "assigned_port_id": session.port_id,
            "port_number": port_number_by_id.get(session.port_id, session.port_id),
            "urgency_score": round(scores["urgency"], 4),
            "aging_score": round(scores["aging"], 4),
            "priority_score": round(scores["priority"], 4),
            "safeguard_activated": False, "session_id": session.id,
            "start_time": session.start_time, "expected_end_time": session.expected_end_time,
        })

    port_numbers = {p.id: p.port_number for p in db.query(ChargingPort).filter(ChargingPort.station_id == station_id).all()}
    pending_rows = []
    for entry, scores, safeguard in rank_waiting_entries(db, station_id, current_time):
        pending_rows.append({
            "queue_entry_id": entry.id, "vehicle_id": entry.vehicle_id,
            "vehicle_identifier": entry.vehicle.vehicle_identifier, "model": entry.vehicle.model,
            "battery_percent": entry.vehicle.battery_percent,
            "requested_energy_kwh": entry.requested_energy_kwh,
            "charging_duration": entry.charging_duration, "arrival_time": entry.arrival_time,
            "deadline": entry.deadline, "waiting_time": max(0, current_time-entry.arrival_time),
            "status": entry.status, "assigned_port_id": entry.assigned_port_id,
            "port_number": port_numbers.get(entry.assigned_port_id),
            "urgency_score": round(scores["urgency"], 4),
            "aging_score": round(scores["aging"], 4),
            "priority_score": round(scores["priority"], 4),
            "safeguard_activated": safeguard, "session_id": None,
            "start_time": None, "expected_end_time": None,
        })

    combined = active_rows + pending_rows
    for index, row in enumerate(combined, start=1):
        row["priority_rank"] = index
    return combined
