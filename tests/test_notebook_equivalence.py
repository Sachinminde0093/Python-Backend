
import pytest
import numpy as np

from app.services.scheduler import (
    EVRequest,
    SchedulingAlgorithm,
    simulate_scheduling,
)


EPSILON = 1e-9

PORTS = 3
URGENCY_WEIGHT = 0.7
AGING_WEIGHT = 0.3
REFERENCE_DURATION = 40
AGING_CAP = 90
MAX_WAIT = 90


def numeric_id(ev_id):
    """Convert EV001 to 1 for notebook-compatible tie-breaking."""
    return int(ev_id.replace("EV", ""))


def reference_priority(ev, current_time):
    """Independent translation of the notebook's EnergyShare formula."""
    laxity = (
        ev.deadline
        - current_time
        - ev.charging_duration
    )

    if laxity <= 0:
        urgency = 1.0
    else:
        urgency = 1 / (
            1 + laxity / REFERENCE_DURATION
        )

    waiting_time = max(
        0.0,
        current_time - ev.arrival_time,
    )

    aging = min(
        waiting_time / AGING_CAP,
        1.0,
    )

    priority = (
        URGENCY_WEIGHT * urgency
        + AGING_WEIGHT * aging
    )

    return urgency, aging, priority


def reference_select(waiting, current_time, algorithm):
    """Independent translation of notebook Cell 3."""

    if algorithm == SchedulingAlgorithm.FCFS:
        return min(
            waiting,
            key=lambda ev: (
                ev.arrival_time,
                numeric_id(ev.id),
            ),
        ), 0

    if algorithm == SchedulingAlgorithm.SJF:
        return min(
            waiting,
            key=lambda ev: (
                ev.charging_duration,
                ev.arrival_time,
                numeric_id(ev.id),
            ),
        ), 0

    if algorithm == SchedulingAlgorithm.HRRN:
        return max(
            waiting,
            key=lambda ev: (
                (
                    current_time
                    - ev.arrival_time
                    + ev.charging_duration
                ) / ev.charging_duration,
                -ev.arrival_time,
                -numeric_id(ev.id),
            ),
        ), 0

    if algorithm == SchedulingAlgorithm.EDF:
        return min(
            waiting,
            key=lambda ev: (
                ev.deadline,
                ev.arrival_time,
                numeric_id(ev.id),
            ),
        ), 0

    if algorithm == SchedulingAlgorithm.ENERGYSHARE_A:
        return max(
            waiting,
            key=lambda ev: (
                reference_priority(
                    ev,
                    current_time,
                )[2],
                -ev.arrival_time,
                -numeric_id(ev.id),
            ),
        ), 0

    if algorithm == SchedulingAlgorithm.ENERGYSHARE_B:
        eligible = [
            ev for ev in waiting
            if current_time - ev.arrival_time >= MAX_WAIT
        ]

        if eligible:
            return min(
                eligible,
                key=lambda ev: (
                    ev.arrival_time,
                    numeric_id(ev.id),
                ),
            ), 1

        return reference_select(
            waiting,
            current_time,
            SchedulingAlgorithm.ENERGYSHARE_A,
        )

    raise ValueError(f"Unsupported algorithm: {algorithm}")


def notebook_reference_simulation(
    vehicles,
    algorithm,
    number_of_ports=PORTS,
):
    """
    Event-driven reference simulator translated from
    Experiment_ES_03_v2.ipynb, Cell 4.
    """

    workload = sorted(
        vehicles,
        key=lambda ev: (
            ev.arrival_time,
            numeric_id(ev.id),
        ),
    )

    next_arrival_index = 0
    waiting = []

    # Each occupied port stores:
    # (EV request, start time, completion time)
    ports = [None] * number_of_ports

    records = []
    safeguard_activations = 0
    current_time = 0.0

    while (
        next_arrival_index < len(workload)
        or waiting
        or any(port is not None for port in ports)
    ):

        next_arrival = (
            workload[next_arrival_index].arrival_time
            if next_arrival_index < len(workload)
            else float("inf")
        )

        completion_times = [
            port[2]
            for port in ports
            if port is not None
        ]

        next_completion = (
            min(completion_times)
            if completion_times
            else float("inf")
        )

        current_time = min(
            next_arrival,
            next_completion,
        )

        if current_time == float("inf"):
            break

        # 1. Process completed charging sessions.
        for port_index in range(number_of_ports):
            port = ports[port_index]

            if (
                port is not None
                and port[2] <= current_time + EPSILON
            ):
                ev, start_time, completion_time = port

                urgency, aging, priority = (
                    reference_priority(ev, start_time)
                )

                waiting_time = (
                    start_time - ev.arrival_time
                )

                records.append({
                    "ev_id": ev.id,
                    "port_number": port_index + 1,
                    "start_time": start_time,
                    "completion_time": completion_time,
                    "waiting_time": waiting_time,
                    "tardiness": max(
                        0.0,
                        completion_time - ev.deadline,
                    ),
                    "deadline_met": (
                        completion_time
                        <= ev.deadline + EPSILON
                    ),
                    "urgency_score": urgency,
                    "aging_score": aging,
                    "priority_score": priority,
                })

                ports[port_index] = None

        # 2. Add all EVs that have arrived.
        while (
            next_arrival_index < len(workload)
            and workload[next_arrival_index].arrival_time
            <= current_time + EPSILON
        ):
            waiting.append(
                workload[next_arrival_index]
            )
            next_arrival_index += 1

        # 3. Dispatch to every free port in port order.
        for port_index in range(number_of_ports):
            if ports[port_index] is not None:
                continue

            if not waiting:
                continue

            selected, safeguard_used = reference_select(
                waiting,
                current_time,
                algorithm,
            )

            safeguard_activations += safeguard_used
            waiting.remove(selected)

            start_time = current_time
            completion_time = (
                start_time + selected.charging_duration
            )

            ports[port_index] = (
                selected,
                start_time,
                completion_time,
            )

    # The notebook sorts its completed records by EV ID.
    records.sort(key=lambda item: numeric_id(item["ev_id"]))

    return records, safeguard_activations


def congested_workload():
    """Workload with simultaneous arrivals and long queue waits."""
    return [
        EVRequest("EV001", "Model A", 0, 110, 180),
        EVRequest("EV002", "Model B", 0, 70, 120),
        EVRequest("EV003", "Model C", 0, 95, 160),
        EVRequest("EV004", "Model D", 0, 40, 100),
        EVRequest("EV005", "Model E", 0, 85, 150),
        EVRequest("EV006", "Model F", 0, 30, 90),
        EVRequest("EV007", "Model G", 15, 100, 200),
        EVRequest("EV008", "Model H", 30, 45, 110),
        EVRequest("EV009", "Model I", 60, 80, 180),
        EVRequest("EV010", "Model J", 90, 35, 160),
    ]


def staggered_workload():
    """Workload with arrivals during active charging sessions."""
    return [
        EVRequest("EV001", "Model A", 0, 40, 100),
        EVRequest("EV002", "Model B", 0, 60, 120),
        EVRequest("EV003", "Model C", 0, 30, 80),
        EVRequest("EV004", "Model D", 10, 55, 130),
        EVRequest("EV005", "Model E", 20, 25, 90),
        EVRequest("EV006", "Model F", 40, 70, 160),
        EVRequest("EV007", "Model G", 50, 35, 120),
        EVRequest("EV008", "Model H", 80, 45, 150),
    ]


@pytest.mark.parametrize(
    "workload_factory",
    [
        congested_workload,
        staggered_workload,
    ],
    ids=[
        "congested-workload",
        "staggered-arrivals",
    ],
)
@pytest.mark.parametrize(
    "algorithm",
    list(SchedulingAlgorithm),
)
def test_backend_matches_notebook_simulator(
    workload_factory,
    algorithm,
):
    vehicles = workload_factory()

    expected_records, expected_safeguards = (
        notebook_reference_simulation(
            vehicles,
            algorithm,
            number_of_ports=PORTS,
        )
    )

    actual = simulate_scheduling(
        vehicles,
        algorithm,
        number_of_ports=PORTS,
    )

    actual_records = {
        item.ev_id: item
        for item in actual.scheduled_vehicles
    }

    expected_by_id = {
        item["ev_id"]: item
        for item in expected_records
    }

    assert set(actual_records) == set(expected_by_id)

    # Compare each EV's scheduling result.
    for ev_id, expected in expected_by_id.items():
        actual_ev = actual_records[ev_id]

        assert actual_ev.port_number == expected["port_number"]

        assert actual_ev.start_time == pytest.approx(
            expected["start_time"]
        )

        assert actual_ev.completion_time == pytest.approx(
            expected["completion_time"]
        )

        assert actual_ev.waiting_time == pytest.approx(
            expected["waiting_time"]
        )

        assert actual_ev.tardiness == pytest.approx(
            expected["tardiness"]
        )

        assert actual_ev.deadline_met == expected["deadline_met"]

        assert actual_ev.urgency_score == pytest.approx(
            expected["urgency_score"]
        )

        assert actual_ev.aging_score == pytest.approx(
            expected["aging_score"]
        )

        assert actual_ev.priority_score == pytest.approx(
            expected["priority_score"]
        )

    # Compare dispatch order.
    expected_dispatch_order = [
        item["ev_id"]
        for item in sorted(
            expected_records,
            key=lambda item: (
                item["start_time"],
                item["port_number"],
            ),
        )
    ]

    actual_dispatch_order = [
        item.ev_id
        for item in sorted(
            actual.scheduled_vehicles,
            key=lambda item: item.position,
        )
    ]

    assert actual_dispatch_order == expected_dispatch_order

    # Compare safeguard activations.
    assert actual.safeguard_activations == expected_safeguards

    # Compare aggregate metrics.
    expected_waits = [
        item["waiting_time"]
        for item in expected_records
    ]

    expected_tardiness = [
        item["tardiness"]
        for item in expected_records
    ]

    expected_deadline_satisfaction = (
        sum(item["deadline_met"] for item in expected_records)
        / len(expected_records)
        * 100
    )

    sorted_waits = sorted(expected_waits)

    percentile_position = 0.95 * (len(sorted_waits) - 1)
    lower_index = int(percentile_position)
    upper_index = (
        lower_index
        if percentile_position.is_integer()
        else lower_index + 1
    )

    fraction = percentile_position - lower_index

    expected_p95 = (
        sorted_waits[lower_index]
        + fraction * (
            sorted_waits[upper_index]
            - sorted_waits[lower_index]
        )
    )

    assert actual.average_wait == pytest.approx(
        sum(expected_waits) / len(expected_waits)
    )

    assert actual.maximum_wait == pytest.approx(
        max(expected_waits)
    )

    assert actual.p95_wait == pytest.approx(expected_p95)

    assert actual.deadline_satisfaction == pytest.approx(
        expected_deadline_satisfaction
    )

    assert actual.average_tardiness == pytest.approx(
        sum(expected_tardiness) / len(expected_tardiness)
    )

    assert actual.vehicles_waiting_90_plus == sum(
        wait >= MAX_WAIT
        for wait in expected_waits
    )

    assert actual.completed_vehicles == len(expected_records)

# ============================================================
# ORIGINAL ES-03_v2 EXPERIMENT CONFIGURATION
# ============================================================

SCENARIO_CONFIG = {
    "Normal Traffic": {
        "arrival_interval": 20,
        "duration_min": 20,
        "duration_max": 60,
        "slack_min": 60,
        "slack_max": 180,
    },
    "High Congestion": {
        "arrival_interval": 10,
        "duration_min": 20,
        "duration_max": 60,
        "slack_min": 60,
        "slack_max": 180,
    },
    "Urgent Deadlines": {
        "arrival_interval": 20,
        "duration_min": 20,
        "duration_max": 60,
        "slack_min": 0,
        "slack_max": 45,
    },
    "Heterogeneous Demand": {
        "arrival_interval": 20,
        "duration_min": 12,
        "duration_max": 120,
        "slack_min": 60,
        "slack_max": 180,
    },
}

SCENARIOS = [
    "Normal Traffic",
    "High Congestion",
    "Urgent Deadlines",
    "Heterogeneous Demand",
]

RANDOM_SEEDS = range(30)
EVS_PER_SCENARIO = 100


# ============================================================
# EXACT NOTEBOOK WORKLOAD GENERATOR
# ============================================================

def generate_notebook_workload(scenario, seed):
    config = SCENARIO_CONFIG[scenario]

    scenario_index = SCENARIOS.index(scenario)

    arrival_rng = np.random.default_rng(
        seed + 10000 + scenario_index * 1000
    )

    duration_rng = np.random.default_rng(
        seed + 20000
    )

    deadline_rng = np.random.default_rng(
        seed + 30000 + scenario_index * 1000
    )

    intervals = arrival_rng.exponential(
        scale=config["arrival_interval"],
        size=EVS_PER_SCENARIO,
    )

    arrival_times = np.cumsum(intervals)

    durations = duration_rng.uniform(
        config["duration_min"],
        config["duration_max"],
        size=EVS_PER_SCENARIO,
    )

    slack = deadline_rng.uniform(
        config["slack_min"],
        config["slack_max"],
        size=EVS_PER_SCENARIO,
    )

    workload = []

    for i in range(EVS_PER_SCENARIO):
        deadline = (
            arrival_times[i]
            + durations[i]
            + slack[i]
        )

        workload.append(
            EVRequest(
                id=f"EV{i + 1:03d}",
                model=f"EV Model {i + 1}",
                arrival_time=float(arrival_times[i]),
                charging_duration=float(durations[i]),
                deadline=float(deadline),
            )
        )

    return workload


# ============================================================
# FULL RESEARCH-WORKLOAD EQUIVALENCE TEST
# ============================================================

@pytest.mark.parametrize(
    "scenario",
    SCENARIOS,
)
@pytest.mark.parametrize(
    "seed",
    RANDOM_SEEDS,
)
@pytest.mark.parametrize(
    "algorithm",
    list(SchedulingAlgorithm),
)
def test_full_research_workload_equivalence(
    scenario,
    seed,
    algorithm,
):
    """
    Compare backend results with the independent
    notebook reference simulator using the original
    100-EV workloads and exact notebook random seeds.
    """

    workload = generate_notebook_workload(
        scenario,
        seed,
    )

    expected_records, expected_safeguards = (
        notebook_reference_simulation(
            workload,
            algorithm,
            number_of_ports=3,
        )
    )

    actual = simulate_scheduling(
        workload,
        algorithm,
        number_of_ports=3,
    )

    expected_by_id = {
        record["ev_id"]: record
        for record in expected_records
    }

    actual_by_id = {
        record.ev_id: record
        for record in actual.scheduled_vehicles
    }

    # Every EV must be present exactly once.
    assert len(expected_by_id) == EVS_PER_SCENARIO
    assert len(actual_by_id) == EVS_PER_SCENARIO
    assert set(expected_by_id) == set(actual_by_id)

    # Compare each EV's scheduling details.
    for ev_id, expected in expected_by_id.items():
        actual_ev = actual_by_id[ev_id]

        assert actual_ev.port_number == expected["port_number"]

        assert actual_ev.start_time == pytest.approx(
            expected["start_time"],
            abs=1e-8,
        )

        assert actual_ev.completion_time == pytest.approx(
            expected["completion_time"],
            abs=1e-8,
        )

        assert actual_ev.waiting_time == pytest.approx(
            expected["waiting_time"],
            abs=1e-8,
        )

        assert actual_ev.tardiness == pytest.approx(
            expected["tardiness"],
            abs=1e-8,
        )

        assert actual_ev.deadline_met == expected["deadline_met"]

        assert actual_ev.urgency_score == pytest.approx(
            expected["urgency_score"],
            abs=1e-8,
        )

        assert actual_ev.aging_score == pytest.approx(
            expected["aging_score"],
            abs=1e-8,
        )

        assert actual_ev.priority_score == pytest.approx(
            expected["priority_score"],
            abs=1e-8,
        )

    # Compare dispatch order.
    expected_order = [
        record["ev_id"]
        for record in sorted(
            expected_records,
            key=lambda record: (
                record["start_time"],
                record["port_number"],
            ),
        )
    ]

    actual_order = [
        record.ev_id
        for record in sorted(
            actual.scheduled_vehicles,
            key=lambda record: record.position,
        )
    ]

    assert actual_order == expected_order

    # Compare safeguard activations.
    assert actual.safeguard_activations == expected_safeguards

    # Compare aggregate metrics.
    expected_waits = [
        record["waiting_time"]
        for record in expected_records
    ]

    expected_tardiness = [
        record["tardiness"]
        for record in expected_records
    ]

    expected_deadline_satisfaction = (
        sum(
            record["deadline_met"]
            for record in expected_records
        )
        / EVS_PER_SCENARIO
        * 100
    )

    expected_p95 = float(
        np.percentile(expected_waits, 95)
    )

    assert actual.average_wait == pytest.approx(
        np.mean(expected_waits),
        abs=1e-8,
    )

    assert actual.maximum_wait == pytest.approx(
        np.max(expected_waits),
        abs=1e-8,
    )

    assert actual.p95_wait == pytest.approx(
        expected_p95,
        abs=1e-8,
    )

    assert actual.deadline_satisfaction == pytest.approx(
        expected_deadline_satisfaction,
        abs=1e-8,
    )

    assert actual.average_tardiness == pytest.approx(
        np.mean(expected_tardiness),
        abs=1e-8,
    )

    assert actual.vehicles_waiting_90_plus == sum(
        wait >= MAX_WAIT
        for wait in expected_waits
    )

    assert actual.completed_vehicles == EVS_PER_SCENARIO

