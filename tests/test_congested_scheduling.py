
from app.services.scheduler import (
    EVRequest,
    compare_all_algorithms,
)


def test_congested_workload():

    vehicles = [
        EVRequest("EV001", "Vehicle A", 0, 30, 100),
        EVRequest("EV002", "Vehicle B", 0, 20, 90),
        EVRequest("EV003", "Vehicle C", 0, 40, 120),
        EVRequest("EV004", "Vehicle D", 0, 15, 80),
        EVRequest("EV005", "Vehicle E", 0, 25, 110),
        EVRequest("EV006", "Vehicle F", 0, 10, 60),
        EVRequest("EV007", "Vehicle G", 0, 45, 130),
        EVRequest("EV008", "Vehicle H", 0, 35, 95),
    ]

    results = compare_all_algorithms(
        vehicles,
        number_of_ports=3
    )

    for name, result in results.items():

        print(f"\n{name}")
        print(
            "Order:",
            [ev.ev_id for ev in result.scheduled_vehicles]
        )
        print("Average wait:", result.average_wait)
        print("Maximum wait:", result.maximum_wait)
        print("P95 wait:", result.p95_wait)
        print("Deadline satisfaction:", result.deadline_satisfaction)


    assert len(results) == 6

    # Every algorithm must schedule all eight EVs.
    for result in results.values():
        assert result.completed_vehicles == 8
