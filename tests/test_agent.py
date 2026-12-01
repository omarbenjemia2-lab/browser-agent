from agent.checks import check
from agent.loop import Agent, Result

from .conftest import ScriptedLLM, act, el


def run(browser, base_url, script, goal="goal", **kw):
    llm = ScriptedLLM(script)
    res = Agent(llm, browser, **kw).run(goal, base_url + "/index.html")
    return res, llm


def test_pagination_task(browser, base_url):
    res, _ = run(browser, base_url, [
        lambda p: act("click", el(p, "Catalog")),
        lambda p: act("click", el(p, "Next")),
        act("done", text="Bamboo Cutting Board"),
    ])
    task = {"expect": {"answer_contains": ["Bamboo Cutting Board"]}}
    assert res.status == "done"
    assert check(task, res, browser.page.inner_text("body"))[0]
    assert "page=2" in res.final_url


def test_contact_form_task(browser, base_url):
    res, _ = run(browser, base_url, [
        lambda p: act("click", el(p, "Contact")),
        lambda p: act("type", el(p, "Full name"), "Alex Martin"),
        lambda p: act("type", el(p, "Email"), "alex@example.com"),
        lambda p: act("select", el(p, "Topic"), "Order issue"),
        lambda p: act("type", el(p, "Message"), "Order 1042 arrived damaged"),
        lambda p: act("click", el(p, "Send message")),
        act("done", text="sent"),
    ])
    task = {"expect": {"url_contains": "thanks.html", "page_contains": ["Alex Martin", "order", "1042"]}}
    ok, reason = check(task, res, browser.page.inner_text("body"))
    assert ok, reason


def test_bad_element_is_reported_and_agent_continues(browser, base_url):
    res, llm = run(browser, base_url, [
        act("click", 999),
        lambda p: act("click", el(p, "FAQ")),
        act("done", text="30 days"),
    ])
    assert res.status == "done"
    assert res.steps[0].outcome.startswith("error: no element with id 999")
    assert "error: no element with id 999" in llm.prompts[1]  # the model sees its mistake


def test_repeated_action_warns_then_aborts(browser, base_url):
    res, llm = run(browser, base_url, [act("scroll", text="down")] * 5, max_repeats=3)
    assert res.status == "stuck"
    assert res.n_steps == 3
    assert "WARNING" in llm.prompts[2]


def test_too_many_errors_in_a_row(browser, base_url):
    res, _ = run(browser, base_url, [act("click", 900 + i) for i in range(5)], max_errors=3)
    assert res.status == "error"
    assert res.n_steps == 3


def test_max_steps(browser, base_url):
    script = [lambda p: act("click", el(p, "FAQ")), lambda p: act("click", el(p, "Home"))] * 5
    res, _ = run(browser, base_url, script, max_steps=4)
    assert res.status == "max_steps"
    assert res.n_steps == 4


def test_fail_action(browser, base_url):
    res, _ = run(browser, base_url, [act("fail", text="no phone number on the site")])
    assert res.status == "failed"
    assert check({"expect": {"fail": True}}, res, "")[0]


def test_llm_error_is_retried_once(browser, base_url):
    res, _ = run(browser, base_url, [RuntimeError("timeout"), act("done", text="x")])
    assert res.status == "done"

    res, _ = run(browser, base_url, [RuntimeError("a"), RuntimeError("b")])
    assert res.status == "error"


def test_history_is_in_prompt(browser, base_url):
    _, llm = run(browser, base_url, [
        lambda p: act("click", el(p, "FAQ")),
        act("done", text="x"),
    ])
    assert "Previous steps:" in llm.prompts[1]
    assert "-> ok" in llm.prompts[1]


def test_check_rejects_made_up_answer_on_impossible_task():
    res = Result("done", "+33 1 23 45 67 89")
    ok, reason = check({"expect": {"fail": True}}, res, "")
    assert not ok and "expected fail()" in reason
