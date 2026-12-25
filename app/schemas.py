"""Контракти даних між агентами (Pydantic) для підготовки ADR за шаблоном MADR."""

from typing import Literal

from pydantic import BaseModel, Field


class AdrContext(BaseModel):
    title: str = Field(description="Short ADR title, e.g. 'Choice of telemetry broker'")
    context: str = Field(
        description="Architectural problem statement, constraints, and environment"
    )
    drivers: list[str] = Field(
        description="2-5 key decision drivers or quality attributes"
    )
    candidate_options: list[str] = Field(
        description="2-4 distinct concrete alternatives to compare"
    )


class OptionArgument(BaseModel):
    option: str = Field(description="Exact option name from candidate_options")
    points: list[str] = Field(
        description="2-4 concise, specific arguments for this option"
    )


class OptionArguments(BaseModel):
    analyses: list[OptionArgument] = Field(description="One entry per candidate option")


class AdrOption(BaseModel):
    name: str = Field(description="Option name")
    summary: str = Field(description="One-sentence description of the option")
    pros: list[str] = Field(description="Key advantages")
    cons: list[str] = Field(description="Key disadvantages and risks")


class AdrConsequences(BaseModel):
    positive: list[str] = Field(
        description="Expected benefits after adopting the decision"
    )
    negative: list[str] = Field(
        description="Trade-offs, costs, and new risks introduced"
    )


class AdrDraft(BaseModel):
    title: str = Field(description="ADR title")
    context: str = Field(
        description="Clear Context section summarizing problem and drivers"
    )
    options: list[AdrOption] = Field(
        description="At least 2 options with pros and cons"
    )
    decision: str = Field(
        description="Chosen option and concise justification tied to drivers"
    )
    chosen_option: str = Field(description="Exact name of the selected option")
    consequences: AdrConsequences = Field(
        description="Positive and negative consequences"
    )


class AdrVerdict(BaseModel):
    decision: Literal["APPROVE", "REVISE"]
    comments: list[str] = Field(
        description="Up to 5 specific actionable improvements if REVISE"
    )
