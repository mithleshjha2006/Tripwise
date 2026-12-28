from groq import APIError
from backend.agents.client import SEARCH_MODELS, groq_chat_with_fallback
from langchain_core.tools import tool

@tool

def get_weather(location:str,travel_date:str)->str:
    """fetching weather details """
    messages = [
    {
        "role": "user",
        "content": f"""
        Search the web for the weather forecast.

        Location: {location}
        Travel date: {travel_date}

        Find and report:
        1. Weather conditions
        2. Expected temperature
        3. Feels-like temperature, if available
        4. Rain probability
        5. Wind speed
        6. Relevant weather warnings

        Include source names and URLs.

        If reliable forecast data is unavailable for this date,
        explicitly say so. Never invent weather information.
        Keep the response concise (under 150 words).
        """
    }
]
    try:
        response = groq_chat_with_fallback(
            SEARCH_MODELS,
            messages=messages,
            tools=[{"type": "browser_search"}],
            tool_choice="required",
            reasoning_effort="low",
            max_completion_tokens=500
        )
        return response.choices[0].message.content or "No reliable weather data returned."
    except APIError as e:
        return f"Weather lookup failed ({type(e).__name__})."