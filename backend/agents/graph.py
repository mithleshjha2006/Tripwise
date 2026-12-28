
import json
import re

from groq import APIError
from langchain_core.messages import SystemMessage, ToolMessage, AIMessage
from langgraph.graph import StateGraph, MessagesState, START, END
from langgraph.prebuilt import ToolNode, tools_condition

from backend.agents.client import (
    AGENT_MODELS,
    build_chat_model,
    call_with_model_fallback,
)
from backend.agents.tools.budget import calculate_trip_budget
from backend.agents.tools.weather import get_weather
from backend.agents.tools.places import search_places


tools = [
    calculate_trip_budget,
    get_weather,
    search_places
]

agent_llms = {
    model: build_chat_model(
        model=model,
        temperature=0.2,
        max_tokens=768,
        timeout=30,
        max_retries=0,
        reasoning_effort="low",
    ).bind_tools(tools)
    for model in AGENT_MODELS
}

llm_with_tools = agent_llms[AGENT_MODELS[0]]


SYSTEM_PROMPT = """
You are TripWise, an AI travel-planning research agent.

Your job is to research travel requests using available tools.

Rules:
1. Use search_places to research attractions and activities.
2. Use get_weather when travel dates are provided.
3. Use calculate_trip_budget to calculate estimated trip expenses.
4. Use actual tool results in your recommendations.
5. Never invent weather forecasts, opening hours or verified prices.
6. Clearly distinguish estimates from verified information.
7. Do not call the same tool repeatedly if it returns an error or rate-limit message.
8. If information is unavailable, say so.
9. Do not claim that reservations or bookings have been made.
10. Preserve source URLs returned by research tools.
11. Never invent source URLs.
12. Call needed tools together in one step and keep your final summary concise (under 200 words).

Gather useful information for the final itinerary.
"""


def call_model(state: MessagesState):

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        *state["messages"]
    ]

    response = call_with_model_fallback(
        models=AGENT_MODELS,
        invoke_fn=lambda model, _: agent_llms[model].invoke(messages),
        retry_exceptions=(APIError,),
        label="Agent",
    )

    return {"messages": [response]}


builder = StateGraph(MessagesState)

builder.add_node("agent", call_model)
builder.add_node("tools", ToolNode(tools))

builder.add_edge(START, "agent")

builder.add_conditional_edges(
    "agent",
    tools_condition,
    {
        "tools": "tools",
        END: END
    }
)

builder.add_edge("tools", "agent")

agent = builder.compile()


def extract_source_urls(content: str) -> list[str]:
    """
    Extract unique HTTP/HTTPS URLs from research results.
    """

    urls = re.findall(
        r'https?://[^\s<>"\']+',
        content
    )

    unique_urls = []

    for url in urls:
        url = url.rstrip(".,;:!?)]}")

        if url not in unique_urls:
            unique_urls.append(url)

    return unique_urls


def run_tripwise_research(user_request: str) -> dict:
    """
    Execute the research agent and preserve complete tool evidence
    and source URLs.
    """

    result = agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": user_request
                }
            ]
        },
        config={"recursion_limit": 10}
    )

    messages = result["messages"]

    research_results = []
    research_sources = []

    seen_sources = set()

    for message in messages:

        if isinstance(message, ToolMessage):

            content = message.content

            if not isinstance(content, str):
                content = json.dumps(
                    content,
                    ensure_ascii=False,
                    default=str
                )

            research_results.append(
                f"TOOL: {message.name}\nRESULT: {content}"
            )

            urls = extract_source_urls(content)

            for url in urls:

                if url not in seen_sources:
                    seen_sources.add(url)

                    research_sources.append({
                        "tool": message.name,
                        "url": url
                    })

    final_response = ""

    for message in reversed(messages):

        if isinstance(message, AIMessage) and not message.tool_calls:
            final_response = str(message.content)
            break

    return {
        "final_response": final_response,
        "research_results": "\n\n".join(research_results),
        "research_sources": research_sources
    }


def run_tripwise_agent(user_request: str) -> str:

    result = run_tripwise_research(user_request)

    return result["final_response"]
