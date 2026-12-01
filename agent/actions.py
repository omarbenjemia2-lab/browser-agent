from typing import Literal

from pydantic import BaseModel, Field

# All fields are required (nullable instead of defaults) so the schema works with
# OpenAI strict structured outputs.


class Action(BaseModel):
    thought: str = Field(description="one or two sentences: what you see and why you pick this action")
    action: Literal["click", "type", "select", "goto", "scroll", "back", "done", "fail"]
    element: int | None = Field(description="element id for click / type / select, else null")
    text: str | None = Field(
        description="text to type, option to select, url for goto, 'up'/'down' for scroll, "
        "final answer for done, reason for fail. null otherwise"
    )
    submit: bool = Field(description="press Enter after typing")

    def key(self) -> tuple:
        return (self.action, self.element, self.text)
