
from app.services.scheduler import (
    EVRequest,
    SchedulingAlgorithm,
    compare_all_algorithms,
    select_next_vehicle,
)


def test_energyshare_b_activates_max_wait_safeguard():
    vehicles = [
        EVRequest("EV001", "Vehicle A", 0, 60, 500),
        EVRequest("EV002", "Vehicle B", 0, 60, 450),
        EVRequest("EV003", "Vehicle C", 0, 60, 400),
        EVRequest("EV004", "Vehicle D", 0, 60, 350),
        EVRequest("EV005", "Vehicle E", 0, 60, 300),
        EVRequest("EV006", "Vehicle F", 0, 60, 250),
        EVRequest("EV007", "Vehicle G", 0, 60, 200),
        EVRequest("EV008", "Vehicle H", 0, 60, 150),
        EVRequest("EV009", "Vehicle I", 0, 60, 100),
        EVRequest("EV010", "Vehicle J", 0, 60, 90),
        EVRequest("EV011", "Vehicle K", 0, 60, 80),
        EVRequest("EV012", "Vehicle L", 0, 60, 70),
    ]

    results = compare_all_algorithms(
        vehicles,
        number_of_ports=3,
    )

    energyshare_a = results["EnergyShare-A"]
    energyshare_b = results["EnergyShare-B"]

    assert energyshare_a.completed_vehicles == 12
    assert energyshare_b.completed_vehicles == 12
    assert energyshare_b.safeguard_activations > 0



def test_energyshare_b_selects_oldest_eligible_vehicle():
    current_time = 120

    waiting_vehicles = [
        EVRequest("EV001", "Vehicle A", 0, 30, 300),
        EVRequest("EV002", "Vehicle B", 20, 30, 300),
        EVRequest("EV003", "Vehicle C", 25, 30, 300),
        EVRequest("EV004", "Vehicle D", 40, 30, 300),
    ]

    selected, safeguard_activated = select_next_vehicle(
        waiting_vehicles=waiting_vehicles,
        current_time=current_time,
        algorithm=SchedulingAlgorithm.ENERGYSHARE_B,
    )

    assert selected.id == "EV001"
    assert safeguard_activated == 1