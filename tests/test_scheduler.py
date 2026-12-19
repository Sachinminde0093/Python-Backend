
import pytest

from app.services.scheduler import (
    EVRequest,
    SchedulingAlgorithm,
    calculate_urgency,
    calculate_aging,
    calculate_energyshare_priority,
    select_next_vehicle,
    simulate_scheduling,
    compare_all_algorithms,
)


# ============================================================
# SAMPLE EV DATA
# ============================================================

@pytest.fixture
def sample_vehicles():

    return [
        EVRequest(
            id="EV001",
            model="Tata Nexon EV",
            arrival_time=0,
            charging_duration=30,
            deadline=100,
            requested_energy_kwh=11
        ),
        EVRequest(
            id="EV002",
            model="MG ZS EV",
            arrival_time=10,
            charging_duration=20,
            deadline=90,
            requested_energy_kwh=7.3
        ),
        EVRequest(
            id="EV003",
            model="Hyundai Ioniq 5",
            arrival_time=15,
            charging_duration=40,
            deadline=120,
            requested_energy_kwh=14.7
        ),
        EVRequest(
            id="EV004",
            model="Kia EV6",
            arrival_time=20,
            charging_duration=15,
            deadline=80,
            requested_energy_kwh=5.5
        ),
        EVRequest(
            id="EV005",
            model="Tesla Model 3",
            arrival_time=25,
            charging_duration=25,
            deadline=110,
            requested_energy_kwh=9.2
        ),
    ]


# ============================================================
# TEST 1: URGENCY CALCULATION
# ============================================================

def test_urgency_calculation():

    urgency = calculate_urgency(
        deadline=100,
        current_time=20,
        charging_duration=40
    )

    # Laxity = 100 - 20 - 40 = 40
    # Urgency = 1 / (1 + 40/40) = 0.5

    assert urgency == pytest.approx(0.5)


# ============================================================
# TEST 2: URGENCY WHEN DEADLINE IS ALREADY AT RISK
# ============================================================

def test_urgency_saturates_at_one():

    urgency = calculate_urgency(
        deadline=50,
        current_time=30,
        charging_duration=30
    )

    assert urgency == 1.0


# ============================================================
# TEST 3: AGING CALCULATION
# ============================================================

def test_aging_calculation():

    aging = calculate_aging(
        arrival_time=20,
        current_time=65
    )

    # Waiting time = 45 minutes
    # Aging = 45 / 90 = 0.5

    assert aging == pytest.approx(0.5)


# ============================================================
# TEST 4: ENERGYSHARE PRIORITY
# ============================================================


def test_energyshare_priority():

    ev = EVRequest(
        id="EV001",
        model="Tata Nexon EV",
        arrival_time=20,
        charging_duration=40,
        deadline=145
    )

    result = calculate_energyshare_priority(
        ev,
        current_time=65
    )

    assert result["urgency"] == pytest.approx(0.5)
    assert result["aging"] == pytest.approx(0.5)
    assert result["priority"] == pytest.approx(0.5)


# ============================================================
# TEST 5: FCFS SELECTION
# ============================================================

def test_fcfs_selects_earliest_arrival(sample_vehicles):

    selected, safeguard = select_next_vehicle(
        sample_vehicles,
        current_time=30,
        algorithm=SchedulingAlgorithm.FCFS
    )

    assert selected.id == "EV001"
    assert safeguard == 0


# ============================================================
# TEST 6: SJF SELECTION
# ============================================================

def test_sjf_selects_shortest_job(sample_vehicles):

    selected, safeguard = select_next_vehicle(
        sample_vehicles,
        current_time=30,
        algorithm=SchedulingAlgorithm.SJF
    )

    assert selected.id == "EV004"
    assert safeguard == 0


# ============================================================
# TEST 7: ENERGYSHARE-B SAFEGUARD
# ============================================================

def test_energyshare_b_safeguard():

    vehicles = [
        EVRequest(
            id="EV001",
            model="Vehicle A",
            arrival_time=0,
            charging_duration=30,
            deadline=200
        ),
        EVRequest(
            id="EV002",
            model="Vehicle B",
            arrival_time=20,
            charging_duration=30,
            deadline=200
        ),
    ]

    selected, safeguard = select_next_vehicle(
        vehicles,
        current_time=100,
        algorithm=SchedulingAlgorithm.ENERGYSHARE_B
    )

    # Both are eligible, but EV001 has waited longer.

    assert selected.id == "EV001"
    assert safeguard == 1


# ============================================================
# TEST 8: THREE-PORT SCHEDULING
# ============================================================

def test_three_port_scheduling(sample_vehicles):

    result = simulate_scheduling(
        vehicles=sample_vehicles,
        algorithm=SchedulingAlgorithm.FCFS,
        number_of_ports=3
    )

    assert len(result.scheduled_vehicles) == 5
    assert result.completed_vehicles == 5

    for vehicle in result.scheduled_vehicles:
        assert 1 <= vehicle.port_number <= 3
        assert vehicle.completion_time >= vehicle.start_time


# ============================================================
# TEST 9: ALL SIX ALGORITHMS
# ============================================================

def test_all_six_algorithms(sample_vehicles):

    results = compare_all_algorithms(
        vehicles=sample_vehicles,
        number_of_ports=3
    )

    assert len(results) == 6

    expected_algorithms = {
        "FCFS",
        "SJF",
        "HRRN",
        "EDF",
        "EnergyShare-A",
        "EnergyShare-B"
    }

    assert set(results.keys()) == expected_algorithms

    for result in results.values():

        assert result.completed_vehicles == 5
        assert result.average_wait >= 0
        assert result.maximum_wait >= 0
        assert result.p95_wait >= 0
        assert 0 <= result.deadline_satisfaction <= 100
        assert result.average_tardiness >= 0


# ============================================================
# TEST 10: DUPLICATE EV IDs MUST BE REJECTED
# ============================================================

def test_duplicate_ev_ids_are_rejected():

    vehicles = [
        EVRequest(
            id="EV001",
            model="Vehicle A",
            arrival_time=0,
            charging_duration=30,
            deadline=100
        ),
        EVRequest(
            id="EV001",
            model="Vehicle B",
            arrival_time=10,
            charging_duration=20,
            deadline=100
        )
    ]

    with pytest.raises(ValueError):
        simulate_scheduling(
            vehicles,
            SchedulingAlgorithm.FCFS
        )

def test_p95_uses_linear_interpolation():
    vehicles = [
        EVRequest("EV001", "Vehicle A", 0, 10, 1000),
        EVRequest("EV002", "Vehicle B", 0, 20, 1000),
        EVRequest("EV003", "Vehicle C", 0, 30, 1000),
        EVRequest("EV004", "Vehicle D", 0, 40, 1000),
        EVRequest("EV005", "Vehicle E", 0, 50, 1000),
    ]

    result = simulate_scheduling(
        vehicles=vehicles,
        algorithm=SchedulingAlgorithm.FCFS,
        number_of_ports=1,
    )

    assert result.p95_wait == pytest.approx(92.0)
