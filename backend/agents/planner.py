from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq

from backend.core.config import settings
from backend.agents.graph import run_tripwise_research
from backend.schemas.itinerary import TravelItinerary


# 1. Prompt for final itinerary generation
itinerary_prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        """
        You are TripWise, an expert travel itinerary generator.

        Generate a practical and personalized travel itinerary.

        RULES:

        1. Follow destination, dates, budget and preferences.
        2. Use the supplied research results.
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

        Generate the final structured itinerary.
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


# 5. Generate complete travel itinerary
def generate_travel_plan(user_request: str) -> TravelItinerary:

    # Step 1: Research using LangGraph
    research = run_tripwise_research(user_request)

    # Step 2: Keep research context concise
    research_results = research["research_results"][:5000]
    agent_summary = research["final_response"][:1500]

    # Step 3: Generate structured itinerary
    itinerary = travel_itinerary_chain.invoke({
        "user_request": user_request,
        "research_results": research_results,
        "agent_summary": agent_summary
    })

    # Step 4: Return validated Pydantic object
    return itinerary