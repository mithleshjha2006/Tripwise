
import json
import logging

from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq

from backend.core.config import settings
from backend.agents.graph import run_tripwise_research
from backend.schemas.itinerary import TravelItinerary

from backend.guardrails.hallucination import (
    verify_itinerary_grounding
)


logger = logging.getLogger(__name__)


class ItineraryGroundingError(RuntimeError):
    """Raised when itinerary claims cannot be sufficiently grounded."""


# 1. Prompt for final itinerary generation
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
        5. Generate exactly the requested number of days.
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

        OUTPUT REQUIREMENTS:

        - Maximum 3 activities per day.
        - Keep activity descriptions concise.
        - Maximum 5 practical tips.
        - Maximum 5 assumptions.
        - All costs must be non-negative integers.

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


# 2. Separate Groq model for structured output
structured_model = ChatGroq(
    model=settings.GROQ_MODEL,
    api_key=settings.GROQ_API_KEY,
    temperature=0.1,
    max_tokens=4096,
    max_retries=2,
    reasoning_effort="low"
)


# 3. Configure structured output
structured_llm = structured_model.with_structured_output(
    TravelItinerary,
    method="json_schema",
    strict=True
)


# 4. Create itinerary chain
travel_itinerary_chain = itinerary_prompt | structured_llm


# 5. Generate and verify complete travel itinerary
def generate_travel_plan(user_request: str) -> TravelItinerary:

    # Step 1: Research using LangGraph
    research = run_tripwise_research(user_request)

    research_results = research["research_results"]
    agent_summary = research["final_response"]
    research_sources = research.get("research_sources", [])

    research_sources_json = json.dumps(
        research_sources,
        ensure_ascii=False,
        indent=2
    )

    # Step 2: Generate structured itinerary
    itinerary = travel_itinerary_chain.invoke({
        "user_request": user_request,
        "research_results": research_results,
        "agent_summary": agent_summary,
        "research_sources": research_sources_json
    })

    # Step 3: Verify itinerary against actual research evidence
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

        # Fail closed: never return an unverified itinerary
        raise ItineraryGroundingError(
            "Unable to verify itinerary grounding"
        )

    # Step 4: Reject unsupported itineraries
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

    # Step 5: Return verified Pydantic object
    logger.info(
        "TripWise itinerary passed grounding verification"
    )

    return itinerary
