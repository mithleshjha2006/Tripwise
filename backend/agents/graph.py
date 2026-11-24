import json

from langchain_core.messages import SystemMessage, ToolMessage, AIMessage
from langgraph.graph import StateGraph, MessagesState, START, END
from langgraph.prebuilt import ToolNode, tools_condition

from backend.agents.client import llm
from backend.agents.tools.budget import calculate_trip_budget
from backend.agents.tools.weather import get_weather
from backend.agents.tools.places import search_places


# Register tools
tools = [
    calculate_trip_budget,
    get_weather,
    search_places
]

# Bind tools to Groq
llm_with_tools = llm.bind_tools(tools)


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
7. Do not call the same tool repeatedly without a reason.
8. If information is unavailable, say so.
9. Do not claim that reservations or bookings have been made.

Gather useful information for the final itinerary.
"""


# LLM node
def call_model(state: MessagesState):

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        *state["messages"]
    ]

    response = llm_with_tools.invoke(messages)

    return {"messages": [response]}


# Build graph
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


def run_tripwise_research(user_request: str) -> dict:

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

    # Collect tool results
    research_results = []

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
                f"TOOL: {message.name}\nRESULT: {content[:3000]}"
            )

    # Extract final LLM response
    final_response = ""

    for message in reversed(messages):
        if isinstance(message, AIMessage) and not message.tool_calls:
            final_response = str(message.content)
            break

    return {
        "final_response": final_response,
        "research_results": "\n\n".join(research_results)
    }


# Backward-compatible function
def run_tripwise_agent(user_request: str) -> str:

    result = run_tripwise_research(user_request)

    return result["final_response"]