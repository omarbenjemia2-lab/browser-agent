import time
from dataclasses import dataclass, field

from .actions import Action
from .browser import ActionError

SYSTEM = """You control a web browser to complete a goal for the user.
Each turn you get the current page (interactive elements with ids, and the page text) and you pick ONE action.

Actions:
- click(element)
- type(element, text, submit) - submit=true presses Enter
- select(element, text) - text is the option label
- goto(text=url)
- scroll(text="down" or "up")
- back()
- done(text=answer) - the goal is complete. For questions, the answer must come from the page
- fail(text=reason) - the goal can't be done on this site. Use it instead of guessing

Only use element ids from the current page, they change after every navigation.
Don't repeat an action that didn't change anything."""


@dataclass
class Step:
    n: int
    url: str
    action: dict
    outcome: str
    ms: int


@dataclass
class Result:
    status: str  # done | failed | max_steps | stuck | error
    answer: str | None
    steps: list[Step] = field(default_factory=list)
    final_url: str = ""

    @property
    def n_steps(self):
        return len(self.steps)


class Agent:
    def __init__(self, llm, browser, max_steps: int = 15, history: int = 8, max_repeats: int = 3, max_errors: int = 3):
        self.llm = llm
        self.browser = browser
        self.max_steps = max_steps
        self.history = history
        self.max_repeats = max_repeats
        self.max_errors = max_errors

    def _prompt(self, goal, steps, obs, warning):
        parts = [f"Goal: {goal}", ""]
        if steps:
            parts.append("Previous steps:")
            for s in steps[-self.history:]:
                a = s.action
                desc = a["action"] + (f" [{a['element']}]" if a["element"] is not None else "") + (f" {a['text']!r}" if a["text"] else "")
                parts.append(f"{s.n}. {desc} -> {s.outcome}")
            parts.append("")
        if warning:
            parts += [f"WARNING: {warning}", ""]
        parts.append(obs.render())
        return "\n".join(parts)

    def _execute(self, a: Action) -> str:
        b = self.browser
        if a.action == "click":
            b.click(a.element)
        elif a.action == "type":
            if a.text is None:
                raise ActionError("type needs text")
            b.type(a.element, a.text, a.submit)
        elif a.action == "select":
            b.select(a.element, a.text or "")
        elif a.action == "goto":
            if not a.text:
                raise ActionError("goto needs a url in text")
            b.goto(a.text)
        elif a.action == "scroll":
            b.scroll(a.text or "down")
        elif a.action == "back":
            b.back()
        return "ok"

    def run(self, goal: str, start_url: str | None = None) -> Result:
        steps: list[Step] = []
        if start_url:
            self.browser.goto(start_url)

        errors_in_a_row = 0
        seen: dict[tuple, int] = {}
        warning = None

        for n in range(1, self.max_steps + 1):
            t = time.perf_counter()
            obs = self.browser.observe()

            try:
                action = self.llm.structured(SYSTEM, self._prompt(goal, steps, obs, warning), Action)
            except Exception as e:
                # one retry, then give up: a broken model call isn't something the agent can fix
                try:
                    action = self.llm.structured(SYSTEM, self._prompt(goal, steps, obs, warning), Action)
                except Exception:
                    return Result("error", f"llm call failed: {e}", steps, obs.url)
            warning = None

            if action.action == "done":
                steps.append(Step(n, obs.url, action.model_dump(), "done", _ms(t)))
                return Result("done", action.text, steps, obs.url)
            if action.action == "fail":
                steps.append(Step(n, obs.url, action.model_dump(), "gave up", _ms(t)))
                return Result("failed", action.text, steps, obs.url)

            # loop detection: same action on the same page over and over
            k = (obs.url, *action.key())
            seen[k] = seen.get(k, 0) + 1
            if seen[k] >= self.max_repeats:
                steps.append(Step(n, obs.url, action.model_dump(), "aborted: repeated action", _ms(t)))
                return Result("stuck", None, steps, obs.url)
            if seen[k] == self.max_repeats - 1:
                warning = "you already tried this exact action on this page. Try something different or fail()."

            try:
                outcome = self._execute(action)
                errors_in_a_row = 0
            except ActionError as e:
                outcome = f"error: {e}"
                errors_in_a_row += 1
            except Exception as e:  # playwright timeouts etc
                outcome = f"error: {type(e).__name__}: {str(e).splitlines()[0][:200]}"
                errors_in_a_row += 1

            steps.append(Step(n, obs.url, action.model_dump(), outcome, _ms(t)))
            if errors_in_a_row >= self.max_errors:
                return Result("error", outcome, steps, self.browser.page.url)

        return Result("max_steps", None, steps, self.browser.page.url)


def _ms(t):
    return round(1000 * (time.perf_counter() - t))
