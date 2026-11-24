import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from backend.database.connection import get_db
from backend.core.dependencies import get_current_user

from backend.models.users import User
from backend.models.trip import Trip
from backend.models.itinerary import Itinerary

from backend.schemas.agent import AgentPlanRequest
from backend.agents.planner import generate_travel_plan


logger = logging.getLogger(__name__)

agent_router = APIRouter(
    prefix="/agent",
    tags=["AI Travel Agent"]
)


@agent_router.post("/trips/{trip_id}/plan")
def create_trip_itinerary(
    trip_id: int,
    request: AgentPlanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # 1. Find trip and verify ownership
    trip = db.query(Trip).filter(
        Trip.id == trip_id,
        Trip.user_id == current_user.id
    ).first()

    if trip is None:
        raise HTTPException(
            status_code=404,
            detail="Trip not found"
        )

    # 2. Calculate trip duration
    duration_days = (
        trip.end_date - trip.start_date
    ).days + 1

    if duration_days <= 0:
        raise HTTPException(
            status_code=400,
            detail="Invalid trip dates"
        )

    # 3. Construct request using database details
    user_request = f"""
    Plan a complete trip with these requirements:

    Destination: {trip.destination}
    Start date: {trip.start_date}
    End date: {trip.end_date}
    Duration: {duration_days} days
    Number of travelers: {request.number_of_travelers}
    Total budget: INR {trip.budget}
    Interests: {request.interests}

    Generate exactly {duration_days} itinerary days.
    Keep the estimated total expense within the budget
    wherever realistically possible.
    """

    # 4. Generate structured itinerary
    try:
        itinerary = generate_travel_plan(user_request)

    except Exception:
        logger.exception("TripWise itinerary generation failed")

        raise HTTPException(
            status_code=502,
            detail="Unable to generate itinerary. Please try again."
        )

    # 5. Validate the generated itinerary
    if len(itinerary.days) != duration_days:
        raise HTTPException(
            status_code=502,
            detail="AI generated an incorrect number of itinerary days. Please retry."
        )

    costs = itinerary.cost_breakdown

    cost_values = [
        costs.transport,
        costs.accommodation,
        costs.food,
        costs.local_transport,
        costs.activities,
        costs.miscellaneous
    ]

    if any(cost < 0 for cost in cost_values):
        raise HTTPException(
            status_code=502,
            detail="AI generated invalid cost values. Please retry."
        )

    # Calculate total using Python, not the LLM
    calculated_total = sum(cost_values)

    updated_breakdown = costs.model_copy(
        update={"total_estimated_cost": calculated_total}
    )

    # Ensure database trip details remain authoritative
    itinerary = itinerary.model_copy(
        update={
            "destination": trip.destination,
            "duration_days": duration_days,
            "number_of_travelers": request.number_of_travelers,
            "cost_breakdown": updated_breakdown
        }
    )

    itinerary_json = itinerary.model_dump(mode="json")

    # 6. Save or update itinerary
    try:
        existing_itinerary = db.query(Itinerary).filter(
            Itinerary.trip_id == trip.id
        ).first()

        if existing_itinerary:
            existing_itinerary.itinerary_data = itinerary_json
        else:
            existing_itinerary = Itinerary(
                trip_id=trip.id,
                itinerary_data=itinerary_json
            )
            db.add(existing_itinerary)

        db.commit()
        db.refresh(existing_itinerary)

    except SQLAlchemyError:
        db.rollback()
        logger.exception("Failed to save itinerary")

        raise HTTPException(
            status_code=500,
            detail="Failed to save itinerary"
        )

    # 7. Return result
    return {
        "message": "Itinerary generated successfully",
        "itinerary_id": existing_itinerary.id,
        "trip_id": trip.id,
        "itinerary": itinerary_json
    }

@agent_router.get("/trips/{trip_id}/itinerary")
def get_saved_itinerary(
    trip_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    trip = db.query(Trip).filter(
        Trip.id == trip_id,
        Trip.user_id == current_user.id
    ).first()

    if trip is None:
        raise HTTPException(
            status_code=404,
            detail="Trip not found"
        )

    itinerary = db.query(Itinerary).filter(
        Itinerary.trip_id == trip_id
    ).first()

    if itinerary is None:
        raise HTTPException(
            status_code=404,
            detail="No itinerary generated for this trip"
        )

    return {
        "itinerary_id": itinerary.id,
        "trip_id": trip.id,
        "itinerary": itinerary.itinerary_data
    }