
import json
import logging

from groq import APIError
from langchain_core.exceptions import OutputParserException
from langchain_core.prompts import ChatPromptTemplate

from backend.agents.client import (
    PLANNER_MODELS,
    build_chat_model,
    call_with_model_fallback,
)
from backend.agents.graph import run_tripwise_research
from backend.schemas.itinerary import TravelItinerary

from backend.guardrails.hallucination import (
    verify_itinerary_grounding
)


logger = logging.getLogger(__name__)


class ItineraryGroundingError(RuntimeError):
    """Raised when itinerary claims cannot be sufficiently grounded."""


itinerary_prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        """
        You are TripWise, an expert travel itinerary generator.

        Generate a practical and personalized travel itinerary.

        RULES:

        1. Follow destination, dates, budget and preferences.
        2. Use the supplied research results as evidence.
        3. Never invent verified weather, prices or opening hours.
        4. Clearly distinguish estimates from verified information.
        5. Generate exactly the requested number of days (include both start date and end date; day_number must run from 1 to duration_days).
        6. Organize activities chronologically.
        7. Include realistic expenses in INR.
        8. Total cost must equal the sum of all cost categories.
        9. Try to stay within the user's budget.
        10. Explain budget limitations in assumptions.
        11. Never claim bookings have been made.
        12. Never invent research sources.
        13. Only use source URLs supplied in RESEARCH SOURCES.
        14. Do not present unsupported information as verified facts.
        15. Clearly identify unavailable information and estimates.
        16. Only include specific transit routes, ferry times, or transport claims that appear in RESEARCH RESULTS; describe unverified logistics only as general estimates in assumptions.

        OUTPUT REQUIREMENTS:

        - Maximum 3 activities per day.
        - Keep each activity description under 15 words and overview under 30 words.
        - Maximum 3 practical tips (brief).
        - Maximum 3 assumptions (brief).
        - All costs must be non-negative integers.
        - Use only plain ASCII text and straight quotes; never use curly quotes.

        Return data matching the TravelItinerary schema.
        """
    ),
    (
        "human",
        """
        USER REQUEST:

        {user_request}

        RESEARCH RESULTS:

        {research_results}

        AGENT SUMMARY:

        {agent_summary}

        RESEARCH SOURCES:

        {research_sources}

        Generate the final structured itinerary using the supplied evidence.
        """
    )
])


planner_chains = {
    model: itinerary_prompt | build_chat_model(
        model=model,
        temperature=0.1,
        max_tokens=2048 if "gpt-oss" in model else 1800,
        timeout=45,
        max_retries=0,
        reasoning_effort="low",
    ).with_structured_output(
        TravelItinerary,
        method="json_schema",
        strict=True
    )
    for model in PLANNER_MODELS
}


def _invoke_itinerary(payload: dict) -> TravelItinerary:
    return call_with_model_fallback(
        models=PLANNER_MODELS,
        invoke_fn=lambda model, _: planner_chains[model].invoke(payload),
        retry_exceptions=(APIError, OutputParserException),
        label="Planner",
    )


def generate_travel_plan(
    user_request: str,
    duration_days: int | None = None
) -> TravelItinerary:

    research = run_tripwise_research(user_request)

    research_results = research["research_results"]
    agent_summary = research["final_response"]
    research_sources = research.get("research_sources", [])

    research_sources_json = json.dumps(
        research_sources,
        ensure_ascii=False,
        indent=2
    )

    itinerary = _invoke_itinerary({
        "user_request": user_request,
        "research_results": research_results,
        "agent_summary": agent_summary,
        "research_sources": research_sources_json
    })

    if duration_days is not None and len(itinerary.days) != duration_days:
        itinerary = _invoke_itinerary({
            "user_request": (
                f"{user_request}\n"
                f"CRITICAL: Your previous output had {len(itinerary.days)} days. "
                f"Return EXACTLY {duration_days} itinerary days numbered 1 through {duration_days}."
            ),
            "research_results": research_results,
            "agent_summary": agent_summary,
            "research_sources": research_sources_json
        })

    try:
        decision = verify_itinerary_grounding(
            user_request=user_request,
            itinerary=itinerary,
            research_results=research_results,
            research_sources=research_sources
        )

    except Exception:
        logger.exception(
            "TripWise hallucination verification failed"
        )

        raise ItineraryGroundingError(
            "Unable to verify itinerary grounding"
        )

    if not decision.grounded:

        logger.warning(
            "TripWise itinerary failed grounding verification. "
            "Unsupported claims: %s. Rationale: %s",
            [
                claim.model_dump()
                for claim in decision.unsupported_claims
            ],
            decision.rationale
        )

        raise ItineraryGroundingError(
            "Generated itinerary contains unsupported claims"
        )

    logger.info(
        "TripWise itinerary passed grounding verification"
    )

    return itinerary
