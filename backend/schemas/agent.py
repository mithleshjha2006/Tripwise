from pydantic import BaseModel, Field


class AgentPlanRequest(BaseModel):

    number_of_travelers: int = Field(
        default=1,
        ge=1,
        le=20
    )

    interests: str = Field(
        default="sightseeing, nature and local culture",
        min_length=1,
        max_length=500
    )