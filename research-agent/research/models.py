from typing import Literal

from pydantic import BaseModel, Field


class ResearchPlan(BaseModel):
    sub_questions: list[str] = Field(description="Focused questions that together answer the main question")


class Finding(BaseModel):
    fact: str = Field(description="One specific fact, number or claim, in your own words")
    url: str = Field(description="The page this fact came from")


class Notes(BaseModel):
    findings: list[Finding]


class Fact(BaseModel):
    statement: str
    source_ids: list[int] = Field(description="Ids of every source that supports this statement")
    confidence: Literal["high", "medium", "low"]


class VerifiedFacts(BaseModel):
    facts: list[Fact]
    conflicts: list[str] = Field(description="Places where sources disagree, one line each")


class Gaps(BaseModel):
    is_complete: bool
    new_questions: list[str] = Field(default_factory=list, max_length=3)


class Source(BaseModel):
    id: int
    title: str
    url: str
