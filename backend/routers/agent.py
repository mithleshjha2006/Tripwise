
import json
import logging

import httpx
from anyio import from_thread
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from backend.database.connection import get_db
from backend.core.config import settings
from backend.core.dependencies import get_current_user
from backend.services.email import send_itinerary_email

from backend.models.users import User
from backend.models.trip import Trip
from backend.models.itinerary import Itinerary

from backend.schemas.agent import AgentPlanRequest
from backend.schemas.itinerary import TravelItinerary

from backend.agents.planner import generate_travel_plan

from backend.guardrails.groq_guardrails import check_prompt_safety

from backend.guardrails.nemo_runtime import (
    run_input_rails,
    run_output_rails,
    GuardrailBlockedError
)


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

    trip = db.query(Trip).filter(
        Trip.id == trip_id,
        Trip.user_id == current_user.id
    ).first()

    if trip is None:
        raise HTTPException(
            status_code=404,
            detail="Trip not found"
        )

    duration_days = (
        trip.end_date - trip.start_date
    ).days + 1

    if duration_days <= 0:
        raise HTTPException(
            status_code=400,
            detail="Invalid trip dates"
        )

    recipient_email = str(request.email) if request.email else None

    personal_lines = []
    if request.full_name:
        personal_lines.append(f"Traveler name: {request.full_name}.")
    if recipient_email:
        personal_lines.append(f"Traveler email: {recipient_email}")
    if request.phone_number:
        personal_lines.append(f"Traveler phone: {request.phone_number}")
    personal_info = ("\n    " + "\n    ".join(personal_lines)) if personal_lines else ""

    user_request = f"""
    Plan a complete trip with these requirements:
{personal_info}
    Destination: {trip.destination}
    Start date: {trip.start_date}
    End date: {trip.end_date}
    Duration: {duration_days} days (inclusive: {trip.start_date} through {trip.end_date})
    Number of travelers: {request.number_of_travelers}
    Total budget: INR {trip.budget}
    Interests: {request.interests}

    Generate exactly {duration_days} itinerary days.
    Keep the estimated total expense within the budget
    wherever realistically possible.
    """

    try:
        user_request = from_thread.run(
            run_input_rails,
            user_request
        )
        masked_input = user_request

    except GuardrailBlockedError:
        logger.warning("TripWise input blocked by NeMo")

        raise HTTPException(
            status_code=400,
            detail="Request blocked by security checks."
        )

    except Exception:
        logger.exception("NeMo input verification failed")

        raise HTTPException(
            status_code=503,
            detail="Input security verification is unavailable."
        )

    try:
        safety_decision = check_prompt_safety(user_request)

    except Exception:
        logger.exception("TripWise prompt safety verification failed")

        raise HTTPException(
            status_code=503,
            detail="Safety verification is temporarily unavailable."
        )

    if safety_decision.violation == 1:
        logger.warning(
            "TripWise blocked an unsafe request. Category: %s",
            safety_decision.category
        )

        raise HTTPException(
            status_code=400,
            detail="This request cannot be processed. Please revise your request."
        )

    try:
        itinerary = generate_travel_plan(
            user_request,
            duration_days=duration_days
        )

    except Exception:
        logger.exception("TripWise itinerary generation failed")

        raise HTTPException(
            status_code=502,
            detail="Unable to generate itinerary. Please try again."
        )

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

    calculated_total = sum(cost_values)

    updated_breakdown = costs.model_copy(
        update={"total_estimated_cost": calculated_total}
    )

    itinerary = itinerary.model_copy(
        update={
            "destination": trip.destination,
            "duration_days": duration_days,
            "number_of_travelers": request.number_of_travelers,
            "cost_breakdown": updated_breakdown
        }
    )

    itinerary_json = itinerary.model_dump(mode="json")

    try:
        itinerary_string = json.dumps(
            itinerary_json,
            ensure_ascii=False
        )

        masked_output = from_thread.run(
            run_output_rails,
            itinerary_string
        )

        itinerary = TravelItinerary.model_validate_json(
            masked_output
        )

        itinerary_json = itinerary.model_dump(mode="json")

    except GuardrailBlockedError:
        logger.warning("TripWise output blocked by NeMo")

        raise HTTPException(
            status_code=502,
            detail="Generated itinerary failed output security checks."
        )

    except Exception:
        logger.exception("NeMo output verification failed")

        raise HTTPException(
            status_code=503,
            detail="Output security verification is unavailable."
        )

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

    email_status = None
    if recipient_email:
        has_smtp = bool(settings.SMTP_EMAIL and settings.SMTP_APP_PASSWORD)
        if not has_smtp and not settings.RESEND_API_KEY:
            email_status = {
                "sent": False,
                "reason": "No email provider configured in .env"
            }
        else:
            try:
                email_response = send_itinerary_email(
                    recipient_email,
                    itinerary_json
                )
                email_status = {
                    "sent": True,
                    "provider": email_response.get("provider"),
                    "email_id": email_response.get("id")
                }
            except httpx.HTTPStatusError as exc:
                logger.exception("Failed to send itinerary email via Resend")
                try:
                    detail = exc.response.json().get("message")
                except ValueError:
                    detail = exc.response.text
                email_status = {
                    "sent": False,
                    "reason": detail or f"Resend HTTP {exc.response.status_code}"
                }
            except Exception as exc:
                logger.exception("Failed to send itinerary email via Resend")
                email_status = {
                    "sent": False,
                    "reason": f"Failed to send email via Resend ({type(exc).__name__})"
                }

    return {
        "message": "Itinerary generated successfully",
        "itinerary_id": existing_itinerary.id,
        "trip_id": trip.id,
        "masked_input": masked_input,
        "email_status": email_status,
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
