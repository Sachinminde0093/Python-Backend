from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.core.database import Base, get_db


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _create_station(client):
    response = client.post("/api/v1/stations/", json={
        "name": "EnergyShare Test Station",
        "location": "Mumbai",
        "number_of_ports": 3,
        "charger_power_kw": 22,
    })
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _add_ev(client, station_id, plate, arrival=0):
    response = client.post("/api/v1/queue/", json={
        "vehicle_identifier": plate,
        "model": "Test EV",
        "battery_percent": 30,
        "station_id": station_id,
        "requested_energy_kwh": 20,
        "charging_duration": 40,
        "arrival_time": arrival,
        "deadline": 120,
    })
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_new_arrivals_are_ranked_and_three_ports_get_reservations(client):
    station_id = _create_station(client)
    for number in range(1, 6):
        _add_ev(client, station_id, f"TEST-{number}")

    dashboard = client.get(f"/api/v1/dashboard/{station_id}?current_time=0")
    assert dashboard.status_code == 200, dashboard.text
    data = dashboard.json()

    assert len(data["priority_queue"]) == 5
    assert sum(item["status"] == "reserved" for item in data["priority_queue"]) == 3
    assert sum(item["status"] == "waiting" for item in data["priority_queue"]) == 2
    assert {item["port_number"] for item in data["priority_queue"] if item["status"] == "reserved"} == {1, 2, 3}
    assert all(port["session_id"] is None for port in data["ports"])


def test_operator_confirmation_starts_only_reserved_ev_and_refills_reservation(client):
    station_id = _create_station(client)
    for number in range(1, 6):
        _add_ev(client, station_id, f"TEST-{number}")

    data = client.get(f"/api/v1/dashboard/{station_id}?current_time=0").json()
    first = next(item for item in data["priority_queue"] if item["status"] == "reserved" and item["port_number"] == 1)

    started = client.post("/api/v1/sessions/start", json={
        "queue_entry_id": first["queue_entry_id"],
        "port_id": first["assigned_port_id"],
        "current_time": 0,
    })
    assert started.status_code == 201, started.text
    session = started.json()
    assert session["status"] == "charging"

    dashboard = client.get(f"/api/v1/dashboard/{station_id}?current_time=1").json()
    port_one = next(port for port in dashboard["ports"] if port["port_number"] == 1)
    assert port_one["session_id"] == session["id"]
    assert port_one["next_queue_entry_id"] is not None

    # Active sessions cannot be interrupted by recalculation or a new arrival.
    active_vehicle = port_one["vehicle_identifier"]
    _add_ev(client, station_id, "TEST-6", arrival=1)
    refreshed = client.get(f"/api/v1/dashboard/{station_id}?current_time=1").json()
    port_one_after = next(port for port in refreshed["ports"] if port["port_number"] == 1)
    assert port_one_after["vehicle_identifier"] == active_vehicle
    assert port_one_after["session_id"] == session["id"]


def test_unreserved_vehicle_cannot_start_and_active_port_cannot_start_second_session(client):
    station_id = _create_station(client)
    for number in range(1, 5):
        _add_ev(client, station_id, f"TEST-{number}")

    dashboard = client.get(f"/api/v1/dashboard/{station_id}?current_time=0").json()
    reserved = next(item for item in dashboard["priority_queue"] if item["status"] == "reserved" and item["port_number"] == 1)
    started = client.post("/api/v1/sessions/start", json={
        "queue_entry_id": reserved["queue_entry_id"],
        "port_id": reserved["assigned_port_id"],
        "current_time": 0,
    })
    assert started.status_code == 201

    unreserved = next(item for item in dashboard["priority_queue"] if item["status"] == "waiting")
    rejected = client.post("/api/v1/sessions/start", json={
        "queue_entry_id": unreserved["queue_entry_id"],
        "port_id": 1,
        "current_time": 1,
    })
    assert rejected.status_code == 409
