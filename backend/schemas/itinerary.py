from pydantic import BaseModel, ConfigDict, Field


class ItineraryActivity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(description="Name of the activity or place")
    description: str = Field(description="What the traveler will do")
    estimated_cost_inr: int = Field(description="Estimated cost in INR")


class ItineraryDay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day_number: int
    theme: str
    activities: list[ItineraryActivity]
    estimated_day_cost_inr: int


class CostBreakdown(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transport: int
    accommodation: int
    food: int
    local_transport: int
    activities: int
    miscellaneous: int
    total_estimated_cost: int


class TravelItinerary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    destination: str
    duration_days: int
    number_of_travelers: int
    overview: str
    cost_breakdown: CostBreakdown
    days: list[ItineraryDay]
    practical_tips: list[str]
    assumptions: list[str]