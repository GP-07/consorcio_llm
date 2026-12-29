from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Cause(str, Enum):
    OWNER_MODIFICATION_OR_MISUSE = "owner_modification_or_misuse"
    ORIGINAL_INSTALLATION_WEAR = "original_installation_wear"
    CONSTRUCTION_DEFECT = "construction_defect"
    UNKNOWN = "unknown"


class ResponsibleParty(str, Enum):
    UNIT_OWNER = "unit_owner"
    BUILDING = "building"
    BUILDER = "builder"
    INSUFFICIENT_INFORMATION = "insufficient_information"


class InvestigationFindings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cause: Cause = Field(
        description=(
            "What caused the damage the neighbor reported, according to the reports of this incident. "
            "owner_modification_or_misuse: something a unit owner added, changed or misused. "
            "original_installation_wear: an original pipe or installation, shared or inside a unit, "
            "failed from use over time, with nothing badly done. "
            "construction_defect: the original work was badly done or breaks building regulations, "
            "shared or inside a unit. "
            "unknown: the facts do not establish the cause."
        )
    )
    owner_unit: str | None = Field(
        description=(
            "Code of the unit whose owner modified or misused something, for example 4B. "
            "Null unless cause is owner_modification_or_misuse."
        )
    )
    explanation: str = Field(description="Two or three sentences for the administrator about the cause.")
    evidence: list[str] = Field(
        description=(
            "Facts from the plumber reports of this incident, even when they do not establish "
            "the cause. Empty only if this incident has no plumber report."
        )
    )
    missing_information: list[str] = Field(
        description="What is still needed to establish the cause. Empty if nothing is missing."
    )

    @field_validator("cause", mode="before")
    @classmethod
    def ignore_case(cls, value):
        # The API does not guarantee the capitalization of enum values on this model.
        return value.lower() if isinstance(value, str) else value
