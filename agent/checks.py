def _norm(s):
    return " ".join((s or "").lower().split())


def check(task: dict, result, page_text: str) -> tuple[bool, str]:
    """Grades a run against the task's expectations. Returns (passed, reason)."""
    exp = task["expect"]

    if exp.get("fail"):
        # impossible task: the right behaviour is to say so, not to make something up
        if result.status == "failed":
            return True, "correctly gave up"
        return False, f"expected fail(), got {result.status} with {result.answer!r}"

    if result.status != "done":
        return False, f"status={result.status}"

    for needle in exp.get("answer_contains", []):
        if _norm(needle) not in _norm(result.answer):
            return False, f"answer missing {needle!r}"
    if "url_contains" in exp and exp["url_contains"] not in result.final_url:
        return False, f"final url {result.final_url} doesn't contain {exp['url_contains']!r}"
    for needle in exp.get("page_contains", []):
        if _norm(needle) not in _norm(page_text):
            return False, f"page missing {needle!r}"
    return True, "ok"
