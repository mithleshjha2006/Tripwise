from pydantic import BaseModel, EmailStr, Field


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

    full_name: str | None = Field(
        default=None,
        max_length=100
    )

    email: EmailStr | None = Field(
        default=None
    )

    phone_number: str | None = Field(
        default=None,
        max_length=30
    )