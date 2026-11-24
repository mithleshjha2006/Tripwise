from backend.agents.client import groq_client
from backend.core.config import settings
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
        """
    }
]
    response = groq_client.chat.completions.create(
    model=settings.GROQ_MODEL,
    messages=messages,
    tools=[{"type": "browser_search"}],
    tool_choice="required",
    reasoning_effort="low",
    max_completion_tokens=2048
)
    result = response.choices[0].message.content
    return result