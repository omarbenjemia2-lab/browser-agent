import pytest

from agent.browser import ActionError


def test_snapshot_lists_interactive_elements(browser, base_url):
    browser.goto(base_url + "/index.html")
    obs = browser.observe()
    labels = [e["label"] for e in obs.elements]
    assert "Catalog" in labels
    assert "Search products" in labels
    assert obs.title == "Northpeak Store"
    assert "Outdoor, kitchen and everyday gear." in obs.text

    rendered = obs.render()
    assert "<input> 'Search products' type=text" in rendered


def test_ids_are_reassigned_after_navigation(browser, base_url):
    browser.goto(base_url + "/index.html")
    first = browser.observe()
    browser.goto(base_url + "/faq.html")
    second = browser.observe()
    assert [e["id"] for e in second.elements] == list(range(1, len(second.elements) + 1))
    assert first.url != second.url


def test_type_and_submit(browser, base_url):
    browser.goto(base_url + "/index.html")
    obs = browser.observe()
    search = next(e["id"] for e in obs.elements if e["label"] == "Search products")
    browser.type(search, "mat", submit=True)
    obs = browser.observe()
    assert "search.html" in obs.url
    assert "Yoga Mat" in obs.text


def test_select_by_label(browser, base_url):
    browser.goto(base_url + "/catalog.html")
    obs = browser.observe()
    cat = next(e["id"] for e in obs.elements if e["tag"] == "select")
    browser.select(cat, "Kitchen")
    obs = browser.observe()
    assert "cat=Kitchen" in obs.url
    assert "Chef Knife" in obs.text and "Yoga Mat" not in obs.text


def test_unknown_element(browser, base_url):
    browser.goto(base_url + "/index.html")
    browser.observe()
    with pytest.raises(ActionError, match="no element with id 999"):
        browser.click(999)


def test_cant_type_into_a_link(browser, base_url):
    browser.goto(base_url + "/index.html")
    obs = browser.observe()
    link = next(e["id"] for e in obs.elements if e["tag"] == "a")
    with pytest.raises(ActionError, match="can't type"):
        browser.type(link, "x")


def test_password_fields_are_blocked(browser):
    browser.page.set_content('<input type="password" aria-label="pw">')
    obs = browser.observe()
    with pytest.raises(ActionError, match="password"):
        browser.type(obs.elements[0]["id"], "secret")


def test_domain_allowlist(browser):
    with pytest.raises(ActionError, match="not allowed"):
        browser.goto("https://example.com")


def test_hidden_elements_are_skipped(browser):
    browser.page.set_content('<button>shown</button><button style="display:none">hidden</button>')
    labels = [e["label"] for e in browser.observe().elements]
    assert labels == ["shown"]
