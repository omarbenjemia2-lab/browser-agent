from dataclasses import dataclass
from urllib.parse import urlparse

# Tags every visible interactive element with data-aid and returns a compact description.
# The LLM refers to elements by these ids instead of writing selectors.
SNAPSHOT_JS = r"""
() => {
  document.querySelectorAll('[data-aid]').forEach(e => e.removeAttribute('data-aid'));
  const sel = 'a[href], button, input:not([type=hidden]), select, textarea, summary, [role=button], [role=link]';
  const out = [];
  let i = 1;
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    if (r.width === 0 || r.height === 0 || style.visibility === 'hidden' || style.display === 'none') continue;
    el.setAttribute('data-aid', i);
    const tag = el.tagName.toLowerCase();
    const label = (el.getAttribute('aria-label') || el.innerText || el.placeholder || el.value || el.name || el.title || '')
      .replace(/\s+/g, ' ').trim().slice(0, 80);
    const item = {id: i, tag, label};
    if (tag === 'input') { item.type = el.type; item.value = el.value; }
    if (tag === 'textarea') item.value = el.value;
    if (tag === 'select') {
      item.value = el.value;
      item.options = [...el.options].map(o => o.text).slice(0, 15);
    }
    if (tag === 'a') item.href = el.getAttribute('href');
    out.push(item);
    i++;
  }
  return out;
}
"""


@dataclass
class Observation:
    url: str
    title: str
    elements: list[dict]
    text: str

    def render(self, max_text: int = 2500) -> str:
        lines = [f"URL: {self.url}", f"Title: {self.title}", "", "Interactive elements:"]
        for e in self.elements:
            extra = ""
            if e["tag"] == "input":
                extra = f" type={e.get('type')} value={e.get('value')!r}"
            elif e["tag"] == "textarea":
                extra = f" value={e.get('value')!r}"
            elif e["tag"] == "select":
                extra = f" value={e.get('value')!r} options={e.get('options')}"
            elif e["tag"] == "a":
                extra = f" -> {e.get('href')}"
            lines.append(f"[{e['id']}] <{e['tag']}> {e['label']!r}{extra}")
        text = self.text if len(self.text) <= max_text else self.text[:max_text] + " ...(truncated)"
        lines += ["", "Page text:", text]
        return "\n".join(lines)


class ActionError(Exception):
    """Raised for actions the model got wrong (bad id, wrong element type...). Fed back to the model."""


class Browser:
    def __init__(self, headless: bool = True, allowed_domains: list[str] | None = None, timeout_ms: int = 8000):
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=headless)
        self.page = self._browser.new_page()
        self.page.set_default_timeout(timeout_ms)
        self.allowed = allowed_domains

    def close(self):
        self._browser.close()
        self._pw.stop()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # --- observe ----------------------------------------------------------
    def observe(self) -> Observation:
        # an action can trigger a navigation slightly later (js redirect, onchange...),
        # in which case the page context dies while we read it. wait and retry.
        for attempt in range(3):
            self._settle()
            try:
                elements = self.page.evaluate(SNAPSHOT_JS)
                text = self.page.inner_text("body") if self.page.query_selector("body") else ""
                return Observation(self.page.url, self.page.title(), elements, " ".join(text.split()))
            except Exception as e:
                if "context was destroyed" not in str(e) or attempt == 2:
                    raise
                self.page.wait_for_timeout(200)

    def _settle(self):
        try:
            self.page.wait_for_load_state("load", timeout=5000)
        except Exception:
            pass  # slow pages still get observed in whatever state they're in

    # --- act --------------------------------------------------------------
    def _check_url(self, url: str):
        if self.allowed is None or url.startswith("file:"):
            return
        host = urlparse(url).hostname or ""
        if not any(host == d or host.endswith("." + d) for d in self.allowed):
            raise ActionError(f"navigation to {host} is not allowed (allowed: {self.allowed})")

    def _el(self, aid: int | None):
        if aid is None:
            raise ActionError("this action needs an element id")
        el = self.page.query_selector(f'[data-aid="{aid}"]')
        if el is None:
            raise ActionError(f"no element with id {aid} on the current page")
        return el

    def goto(self, url: str):
        self._check_url(url)
        self.page.goto(url)

    def click(self, aid: int):
        el = self._el(aid)
        href = el.get_attribute("href")
        if href:
            self._check_url(self.page.evaluate("h => new URL(h, location.href).href", href))
        el.click()

    def type(self, aid: int, text: str, submit: bool = False):
        el = self._el(aid)
        tag = el.evaluate("e => e.tagName.toLowerCase()")
        if tag not in ("input", "textarea"):
            raise ActionError(f"element {aid} is a <{tag}>, can't type into it")
        if el.get_attribute("type") == "password":
            raise ActionError("typing into password fields is disabled")
        el.fill(text)
        if submit:
            el.press("Enter")

    def select(self, aid: int, option: str):
        el = self._el(aid)
        if el.evaluate("e => e.tagName.toLowerCase()") != "select":
            raise ActionError(f"element {aid} is not a <select>")
        try:
            el.select_option(label=option)
        except Exception:
            el.select_option(value=option)

    def scroll(self, direction: str = "down"):
        self.page.mouse.wheel(0, 800 if direction != "up" else -800)

    def back(self):
        self.page.go_back()
