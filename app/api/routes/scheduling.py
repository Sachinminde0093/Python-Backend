
from fastapi import APIRouter, HTTPException

from app.schemas.scheduling import (
    SchedulingRequest,
    SchedulingComparisonResponse,
    AlgorithmResultResponse,
)

from app.services.scheduler import (
    EVRequest,
    compare_all_algorithms,
)


router = APIRouter(
    prefix="/scheduling",
    tags=["Scheduling"]
)


@router.post(
    "/compare",
    response_model=SchedulingComparisonResponse
)
def compare_scheduling_algorithms(
    request: SchedulingRequest
):

    try:
        # Convert validated API input into scheduler input.
        vehicles = [
            EVRequest(
                id=vehicle.id,
                model=vehicle.model,
                arrival_time=vehicle.arrival_time,
                charging_duration=vehicle.charging_duration,
                deadline=vehicle.deadline,
                requested_energy_kwh=vehicle.requested_energy_kwh,
            )
            for vehicle in request.vehicles
        ]

        # Execute all six scheduling algorithms.
        results = compare_all_algorithms(
            vehicles=vehicles,
            number_of_ports=request.number_of_ports
        )

        # Convert scheduling results into API response format.
        formatted_results = {
            name: AlgorithmResultResponse(
                algorithm=result.algorithm,

                scheduled_vehicles=result.scheduled_vehicles,

                average_wait=result.average_wait,
                maximum_wait=result.maximum_wait,
                p95_wait=result.p95_wait,

                deadline_satisfaction=result.deadline_satisfaction,
                average_tardiness=result.average_tardiness,

                vehicles_waiting_90_plus=result.vehicles_waiting_90_plus,
                safeguard_activations=result.safeguard_activations,

                completed_vehicles=result.completed_vehicles,
                execution_time_ms=result.execution_time_ms,
                makespan=max((vehicle.completion_time for vehicle in result.scheduled_vehicles), default=0.0),
                total_completion_time=max((vehicle.completion_time for vehicle in result.scheduled_vehicles), default=0.0),
            )
            for name, result in results.items()
        }

        return SchedulingComparisonResponse(
            results=formatted_results
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Scheduling execution failed."
        ) from error
