
from dataclasses import dataclass
from enum import Enum
from math import ceil, floor
from time import perf_counter
from typing import Optional


# ============================================================
# 1. PROJECT CONFIGURATION
# ============================================================

CHARGING_PORTS = 3
CHARGER_POWER_KW = 22

URGENCY_WEIGHT = 0.7
AGING_WEIGHT = 0.3

REFERENCE_DURATION_MINUTES = 40
AGING_CAP_MINUTES = 90
MAX_WAIT_MINUTES = 90


# ============================================================
# 2. SCHEDULING ALGORITHMS
# ============================================================

class SchedulingAlgorithm(str, Enum):
    FCFS = "FCFS"
    SJF = "SJF"
    HRRN = "HRRN"
    EDF = "EDF"
    ENERGYSHARE_A = "EnergyShare-A"
    ENERGYSHARE_B = "EnergyShare-B"


# ============================================================
# 3. EV INPUT MODEL
# ============================================================

@dataclass
class EVRequest:
    """
    Represents an EV waiting for a charging port.

    arrival_time:
        Simulation minute when the EV joins the queue.

    charging_duration:
        Required charging time in minutes.

    deadline:
        Absolute simulation minute by which charging should finish.
    """

    id: str
    model: str
    arrival_time: float
    charging_duration: float
    deadline: float
    requested_energy_kwh: float = 0.0


# ============================================================
# 4. SCHEDULED EV RESULT
# ============================================================

@dataclass
class ScheduledEV:
    ev_id: str
    model: str
    position: int
    port_number: int

    arrival_time: float
    start_time: float
    completion_time: float

    charging_duration: float
    waiting_time: float
    deadline: float
    tardiness: float

    urgency_score: float
    aging_score: float
    priority_score: float

    deadline_met: bool


# ============================================================
# 5. SCHEDULING RESULT
# ============================================================

@dataclass
class SchedulingResult:
    algorithm: str
    scheduled_vehicles: list[ScheduledEV]

    average_wait: float
    maximum_wait: float
    p95_wait: float

    deadline_satisfaction: float
    average_tardiness: float

    vehicles_waiting_90_plus: int
    safeguard_activations: int

    completed_vehicles: int
    execution_time_ms: float


# ============================================================
# 6. ENERGYSHARE PRIORITY CALCULATION
# ============================================================

def calculate_urgency(
    deadline: float,
    current_time: float,
    charging_duration: float
) -> float:

    laxity = deadline - current_time - charging_duration

    if laxity <= 0:
        return 1.0

    return 1 / (
        1 + laxity / REFERENCE_DURATION_MINUTES
    )


def calculate_aging(
    arrival_time: float,
    current_time: float
) -> float:

    waiting_time = max(0, current_time - arrival_time)

    return min(
        waiting_time / AGING_CAP_MINUTES,
        1.0
    )


def calculate_energyshare_priority(
    ev: EVRequest,
    current_time: float
) -> dict:

    urgency = calculate_urgency(
        deadline=ev.deadline,
        current_time=current_time,
        charging_duration=ev.charging_duration
    )

    aging = calculate_aging(
        arrival_time=ev.arrival_time,
        current_time=current_time
    )

    priority = (
        URGENCY_WEIGHT * urgency
        + AGING_WEIGHT * aging
    )

    return {
        "urgency": urgency,
        "aging": aging,
        "priority": priority
    }


# ============================================================
# 7. ALGORITHM SELECTION
# ============================================================

def select_next_vehicle(
    waiting_vehicles: list[EVRequest],
    current_time: float,
    algorithm: SchedulingAlgorithm
) -> tuple[EVRequest, int]:

    """
    Selects the next EV to receive a free charging port.

    Returns:
        Selected EV and safeguard activation (0 or 1).
    """

    if not waiting_vehicles:
        raise ValueError("Waiting queue is empty.")

    # --------------------------------------------------------
    # FCFS: Earliest arrival first
    # --------------------------------------------------------

    if algorithm == SchedulingAlgorithm.FCFS:

        selected = min(
            waiting_vehicles,
            key=lambda ev: (ev.arrival_time, ev.id)
        )

        return selected, 0

    # --------------------------------------------------------
    # SJF: Shortest charging duration first
    # --------------------------------------------------------

    if algorithm == SchedulingAlgorithm.SJF:

        selected = min(
            waiting_vehicles,
            key=lambda ev: (
                ev.charging_duration,
                ev.arrival_time,
                ev.id
            )
        )

        return selected, 0

    # --------------------------------------------------------
    # HRRN: Highest Response Ratio Next
    # --------------------------------------------------------

    if algorithm == SchedulingAlgorithm.HRRN:

        def response_ratio(ev: EVRequest) -> float:

            waiting_time = current_time - ev.arrival_time

            return (
                waiting_time + ev.charging_duration
            ) / ev.charging_duration

        selected = max(
            waiting_vehicles,
            key=lambda ev: (
                response_ratio(ev),
                -ev.arrival_time,
                -int(ev.id.replace("EV", ""))
                )
            )

        return selected, 0

    # --------------------------------------------------------
    # EDF: Earliest Deadline First
    # --------------------------------------------------------

    if algorithm == SchedulingAlgorithm.EDF:

        selected = min(
            waiting_vehicles,
            key=lambda ev: (
                ev.deadline,
                ev.arrival_time,
                ev.id
            )
        )

        return selected, 0

    # --------------------------------------------------------
    # EnergyShare-A: Urgency + Aging
    # --------------------------------------------------------

    if algorithm == SchedulingAlgorithm.ENERGYSHARE_A:

        def energyshare_score(ev: EVRequest) -> float:

            result = calculate_energyshare_priority(
                ev,
                current_time
            )

            return result["priority"]

        selected = max(
            waiting_vehicles,
            key=lambda ev: (
                energyshare_score(ev),
                -ev.arrival_time,
                -int(ev.id.replace("EV", ""))
                )
            )

        return selected, 0

    # --------------------------------------------------------
    # EnergyShare-B: EnergyShare-A + Maximum Wait Safeguard
    # --------------------------------------------------------

    if algorithm == SchedulingAlgorithm.ENERGYSHARE_B:

        eligible = [
            ev for ev in waiting_vehicles
            if current_time - ev.arrival_time >= MAX_WAIT_MINUTES
        ]

        # If an EV has waited 90 minutes or more,
        # dispatch the oldest eligible EV.

        if eligible:

            selected = min(
                eligible,
                key=lambda ev: (
                    ev.arrival_time,
                    ev.id
                )
            )

            return selected, 1

        # Otherwise use the EnergyShare-A priority formula.

        selected, _ = select_next_vehicle(
            waiting_vehicles,
            current_time,
            SchedulingAlgorithm.ENERGYSHARE_A
        )

        return selected, 0

    raise ValueError(f"Unsupported algorithm: {algorithm}")


# ============================================================
# 8. MULTI-PORT SCHEDULING SIMULATION
# ============================================================

def simulate_scheduling(
    vehicles: list[EVRequest],
    algorithm: SchedulingAlgorithm,
    number_of_ports: int = CHARGING_PORTS
) -> SchedulingResult:

    if number_of_ports < 1:
        raise ValueError("At least one charging port is required.")

    if len({ev.id for ev in vehicles}) != len(vehicles):
        raise ValueError("EV IDs must be unique.")

    for ev in vehicles:
        if ev.charging_duration <= 0:
            raise ValueError(
                f"Invalid charging duration for EV {ev.id}"
            )

        if ev.arrival_time < 0:
            raise ValueError(
                f"Invalid arrival time for EV {ev.id}"
            )

    execution_start = perf_counter()

    
    # Sort all EVs by arrival time and then ID.
    sorted_vehicles = sorted(
        vehicles,
        key=lambda ev: (ev.arrival_time, ev.id)
    )

    waiting_vehicles: list[EVRequest] = []

    # Track EVs currently charging on each port.
    # Key = zero-based port index.
    # Value = completion time.
    active_ports: dict[int, float] = {}

    scheduled: list[ScheduledEV] = []

    safeguard_activations = 0

    current_time = 0.0
    next_arrival_index = 0
    completed_count = 0

    while completed_count < len(sorted_vehicles):

        # Find the next arrival event.
        if next_arrival_index < len(sorted_vehicles):
            next_arrival_time = sorted_vehicles[
                next_arrival_index
            ].arrival_time
        else:
            next_arrival_time = float("inf")

        # Find the next charging completion event.
        if active_ports:
            next_completion_time = min(active_ports.values())
        else:
            next_completion_time = float("inf")

        # Advance to the next event.
        current_time = min(
            next_arrival_time,
            next_completion_time
        )

        # 1. Release all ports whose charging has completed.
        completed_ports = [
            port
            for port, completion_time in active_ports.items()
            if completion_time <= current_time + 1e-9
        ]

        for port in completed_ports:
            del active_ports[port]
            completed_count += 1

        # 2. Add all EVs that have arrived.
        while (
            next_arrival_index < len(sorted_vehicles)
            and sorted_vehicles[next_arrival_index].arrival_time
            <= current_time + 1e-9
        ):
            waiting_vehicles.append(
                sorted_vehicles[next_arrival_index]
            )
            next_arrival_index += 1

        # 3. Check ports in ascending order.
        for port_number in range(number_of_ports):

            # Skip ports that are currently charging.
            if port_number in active_ports:
                continue

            # Skip if nobody is waiting.
            if not waiting_vehicles:
                continue

            # Select the next EV using the requested algorithm.
            selected, safeguard_used = select_next_vehicle(
                waiting_vehicles,
                current_time,
                algorithm
            )

            safeguard_activations += safeguard_used

            waiting_vehicles.remove(selected)

            start_time = current_time

            completion_time = (
                start_time + selected.charging_duration
            )

            waiting_time = (
                start_time - selected.arrival_time
            )

            tardiness = max(
                0.0,
                completion_time - selected.deadline
            )

            priority_data = calculate_energyshare_priority(
                selected,
                current_time
            )

            scheduled.append(
                ScheduledEV(
                    ev_id=selected.id,
                    model=selected.model,
                    position=len(scheduled) + 1,
                    port_number=port_number + 1,

                    arrival_time=selected.arrival_time,
                    start_time=start_time,
                    completion_time=completion_time,

                    charging_duration=selected.charging_duration,
                    waiting_time=waiting_time,
                    deadline=selected.deadline,
                    tardiness=tardiness,

                    urgency_score=priority_data["urgency"],
                    aging_score=priority_data["aging"],
                    priority_score=priority_data["priority"],

                    deadline_met=(
                        completion_time <= selected.deadline + 1e-9
                    )
                )
            )

            # Mark this port as occupied until charging completes.
            active_ports[port_number] = completion_time


    # ========================================================
    # 9. PERFORMANCE METRICS
    # ========================================================

    waits = sorted(
        item.waiting_time for item in scheduled
    )

    tardiness_values = [
        item.tardiness for item in scheduled
    ]

    count = len(scheduled)

    average_wait = (
        sum(waits) / count if count else 0.0
    )

    maximum_wait = (
        max(waits) if waits else 0.0
    )

    if count:
        percentile_position = 0.95 * (count - 1)
        lower_index = floor(percentile_position)
        upper_index = ceil(percentile_position)
        fraction = percentile_position - lower_index
        p95_wait = (
            waits[lower_index]+ fraction * (
            waits[upper_index] - waits[lower_index]
        )
    )
    else:
        p95_wait = 0.0

    deadline_satisfaction = (
        sum(item.deadline_met for item in scheduled)
        / count * 100
        if count else 0.0
    )

    average_tardiness = (
        sum(tardiness_values) / count
        if count else 0.0
    )

    vehicles_waiting_90_plus = sum(
        item.waiting_time >= MAX_WAIT_MINUTES
        for item in scheduled
    )

    execution_time_ms = (
        perf_counter() - execution_start
    ) * 1000

    return SchedulingResult(
        algorithm=algorithm.value,
        scheduled_vehicles=scheduled,

        average_wait=average_wait,
        maximum_wait=maximum_wait,
        p95_wait=p95_wait,

        deadline_satisfaction=deadline_satisfaction,
        average_tardiness=average_tardiness,

        vehicles_waiting_90_plus=vehicles_waiting_90_plus,
        safeguard_activations=safeguard_activations,

        completed_vehicles=count,
        execution_time_ms=execution_time_ms
    )


# ============================================================
# 10. COMPARE ALL SIX ALGORITHMS
# ============================================================

def compare_all_algorithms(
    vehicles: list[EVRequest],
    number_of_ports: int = CHARGING_PORTS
) -> dict[str, SchedulingResult]:

    results = {}

    for algorithm in SchedulingAlgorithm:

        results[algorithm.value] = simulate_scheduling(
            vehicles=vehicles,
            algorithm=algorithm,
            number_of_ports=number_of_ports
        )

    return results
