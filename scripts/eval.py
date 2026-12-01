"""
Runs every task in evals/tasks.json against the local test shop.

    python scripts/eval.py
    python scripts/eval.py --only pagination contact_form
"""
import argparse
import json
import statistics
import sys
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.browser import Browser
from agent.checks import check
from agent.llm import LLM
from agent.loop import Agent
from agent.server import serve

p = argparse.ArgumentParser()
p.add_argument("--tasks", default=str(ROOT / "evals" / "tasks.json"))
p.add_argument("--model", default=None)
p.add_argument("--max-steps", type=int, default=15)
p.add_argument("--only", nargs="*")
p.add_argument("--out", default="runs")
args = p.parse_args()

tasks = json.load(open(args.tasks, encoding="utf-8"))
if args.only:
    tasks = [t for t in tasks if t["id"] in args.only]

rows = []
with serve(str(ROOT / "sites" / "shop")) as base:
    for t in tasks:
        llm = LLM(args.model)
        start = time.perf_counter()
        # fresh browser per task so no state leaks between tasks
        with Browser(allowed_domains=["127.0.0.1"]) as b:
            res = Agent(llm, b, max_steps=args.max_steps).run(t["goal"], base + "/index.html")
            page_text = b.page.inner_text("body")
        passed, reason = check(t, res, page_text)
        rows.append({
            "id": t["id"],
            "passed": passed,
            "reason": reason,
            "status": res.status,
            "answer": res.answer,
            "steps": res.n_steps,
            "action_errors": sum(s.outcome.startswith("error") for s in res.steps),
            "seconds": round(time.perf_counter() - start, 1),
            "tokens": llm.usage["prompt_tokens"] + llm.usage["completion_tokens"],
            "trace": [asdict(s) for s in res.steps],
        })
        print(f"{'PASS' if passed else 'FAIL'}  {t['id']:<22} steps={res.n_steps:<3} {reason}")

n = len(rows)
summary = {
    "tasks": n,
    "success_rate": round(sum(r["passed"] for r in rows) / n, 2),
    "avg_steps": round(statistics.mean(r["steps"] for r in rows), 1),
    "action_errors": sum(r["action_errors"] for r in rows),
    "statuses": {s: sum(r["status"] == s for r in rows) for s in sorted({r["status"] for r in rows})},
    "p50_seconds": statistics.median(r["seconds"] for r in rows),
    "avg_tokens": round(statistics.mean(r["tokens"] for r in rows)),
}
print("\n" + json.dumps(summary, indent=1))

Path(args.out).mkdir(exist_ok=True)
with open(Path(args.out) / "eval.json", "w", encoding="utf-8") as f:
    json.dump({"args": vars(args), "summary": summary, "rows": rows}, f, indent=1)
