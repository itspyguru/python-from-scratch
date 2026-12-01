from typing import Literal

from pydantic import BaseModel, Field


class Chart(BaseModel):
    """how to draw the result"""
    kind: Literal["bar", "line", "pie", "number", "table"] = Field(
        description="line for anything over time, bar to compare groups, pie only for shares of a whole (max 6 slices), "
                    "number for a single value, table when a chart wouldn't help")
    x: str | None = Field(None, description="result column for the x axis (or pie labels)")
    y: str | None = Field(None, description="result column for the y axis (or pie values / the single number)")
    color: str | None = Field(None, description="optional result column that splits the data into coloured series")
    title: str = Field(description="short chart title, like 'Revenue by month'")


class Answer(BaseModel):
    sql: str = Field(description="the final SELECT query that answers the question")
    explanation: str = Field(description="what the query does, in one or two plain sentences")
    chart: Chart
    insight: str = Field(description="the answer in one or two sentences, with the real numbers you saw")
    follow_ups: list[str] = Field(description="2-3 short follow-up questions worth asking next", max_length=3)
