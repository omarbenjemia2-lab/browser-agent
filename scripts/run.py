"""
    python scripts/run.py "What is the price of the Chef Knife?"                # local test shop
    python scripts/run.py "..." --url https://example.com --allow example.com  # real site
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.browser import Browser
from agent.llm import LLM
from agent.loop import Agent
from agent.server import serve

p = argparse.ArgumentParser()
p.add_argument("goal")
p.add_argument("--url", default=None, help="start url, defaults to the local test shop")
p.add_argument("--allow", nargs="*", default=None, help="allowed domains")
p.add_argument("--model", default=None)
p.add_argument("--max-steps", type=int, default=15)
p.add_argument("--show", action="store_true", help="run with a visible browser window")
args = p.parse_args()


def go(start, allowed):
    llm = LLM(args.model)
    with Browser(headless=not args.show, allowed_domains=allowed) as b:
        res = Agent(llm, b, max_steps=args.max_steps).run(args.goal, start)

    for s in res.steps:
        a = s.action
        print(f"{s.n:>2}. {a['action']:<6} el={a['element']} text={a['text']!r}  -> {s.outcome}  ({s.ms}ms)")
        print(f"    {a['thought']}")
    print(f"\nstatus: {res.status}")
    print(f"answer: {res.answer}")
    print(f"tokens: {dict(llm.usage)}")


if args.url:
    go(args.url, args.allow)
else:
    with serve(str(ROOT / "sites" / "shop")) as base:
        go(base + "/index.html", ["127.0.0.1"])
