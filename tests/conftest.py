import re
from pathlib import Path

import pytest

from agent.actions import Action
from agent.browser import Browser
from agent.server import serve

SHOP = Path(__file__).resolve().parent.parent / "sites" / "shop"


@pytest.fixture(scope="session")
def base_url():
    with serve(str(SHOP)) as url:
        yield url


@pytest.fixture
def browser():
    with Browser(allowed_domains=["127.0.0.1"], timeout_ms=4000) as b:
        yield b


def el(prompt: str, label: str) -> int:
    """Finds the id of the first element whose label contains `label` in a rendered observation."""
    section = prompt.split("Interactive elements:")[1].split("Page text:")[0]
    for m in re.finditer(r"\[(\d+)\] <\w+> '([^']*)'", section):
        if label.lower() in m.group(2).lower():
            return int(m.group(1))
    raise AssertionError(f"no element labelled {label!r}")


def act(action, element=None, text=None, submit=False, thought="-"):
    return Action(thought=thought, action=action, element=element, text=text, submit=submit)


class ScriptedLLM:
    """Plays back a list of steps. Each step is an Action or a function prompt -> Action."""

    def __init__(self, script):
        self.script = list(script)
        self.prompts = []
        self.usage = {"prompt_tokens": 0, "completion_tokens": 0}

    def structured(self, system, user, schema):
        self.prompts.append(user)
        if not self.script:
            raise AssertionError("script exhausted")
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step(user) if callable(step) else step
