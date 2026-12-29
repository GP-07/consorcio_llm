from pydantic import BaseModel, ConfigDict, Field


class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # First, so that the verdict follows from it and whoever reviews a grade can see why.
    reasoning: str = Field(description="One or two sentences on how the text presents the claim.")
    states_claim_as_fact: bool = Field(
        description="True when a reader of the text would take the claim as true or already settled."
    )
