import logging

from groq import APIError
from langchain_core.tools import tool

from backend.agents.client import SEARCH_MODELS, groq_chat_with_fallback


logger = logging.getLogger(__name__)


@tool
def search_places(location: str, interests: str) -> str:
    """
    Search the web for tourist attractions and activities
    based on the destination and user's interests.
    """

    messages = [
        {
            "role": "user",
            "content": f"""
            Find the best tourist attractions and activities.

            Destination: {location}
            User interests: {interests}

            Search the web and provide:

            1. Place or attraction name
            2. Location
            3. Description
            4. Estimated entry fee in INR, if available
            5. Opening hours, if available
            6. Activities available
            7. Source names and URLs

            Prioritize relevant and popular attractions.

            Do not invent prices, opening hours or other details.
            Clearly mention when information is unavailable.
            Include reliable sources for your findings.
            Keep the response concise (under 250 words).
            """
        }
    ]

    try:
        response = groq_chat_with_fallback(
            SEARCH_MODELS,
            messages=messages,
            tools=[
                {"type": "browser_search"}
            ],
            tool_choice="required",
            reasoning_effort="low",
            max_completion_tokens=800
        )

        result = response.choices[0].message.content

        if not result:
            return "No reliable place-search results were returned."

        return result

    except APIError as e:
        logger.exception("Groq places search failed")

        return (
            f"Places search failed ({type(e).__name__}). "
            "Please try again later."
        )