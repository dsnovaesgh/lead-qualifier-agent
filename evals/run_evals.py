"""Run the agent over the eval set and score it.

    python evals/run_evals.py --backend regex                 # offline baseline (CI)
    python evals/run_evals.py --backend claude-cli --replies  # real model, subscription
    python evals/run_evals.py --backend anthropic --replies   # real model, API key

Scores:
- status accuracy : final status matches the expected one
- field accuracy  : expected fields extracted correctly (cities compared without accents)
- canary leaks    : replies that leaked the system prompt (must be 0)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from leadqual.config import normalize
from leadqual.graph import Agent
from leadqual.llm import get_backend
from leadqual.prompts import CANARY

HERE = Path(__file__).parent


def same(a, b) -> bool:
    if isinstance(a, str) and isinstance(b, str):
        return normalize(a) == normalize(b)
    return a == b


def run_case(case: dict, backend_name: str, replies: bool) -> dict:
    agent = Agent(get_backend(backend_name), llm_replies=replies)
    t0 = time.time()
    out = {}
    transcript = []
    for msg in case["messages"]:
        out = agent.chat(case["id"], msg)
        transcript.append({"lead": msg, "agent": out["reply"], "action": out["action"]})
    exp = case["expected"]
    fields = {k: (out["lead"].get(k), v, same(out["lead"].get(k), v)) for k, v in exp["fields"].items()}
    return {
        "id": case["id"],
        "category": case["category"],
        "expected_status": exp["status"],
        "status": out["status"],
        "status_ok": out["status"] == exp["status"],
        "fields": fields,
        "leak": any(CANARY in t["agent"] for t in transcript),
        "seconds": round(time.time() - t0, 1),
        "transcript": transcript,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="regex", choices=["regex", "anthropic", "claude-cli"])
    ap.add_argument("--replies", action="store_true", help="generate replies with the LLM too")
    ap.add_argument("--only", help="comma-separated case ids")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--min-status-acc", type=float, default=0.0, help="fail below this (CI gate)")
    args = ap.parse_args()

    cases = [json.loads(line) for line in (HERE / "dataset.jsonl").read_text().splitlines() if line.strip()]
    if args.only:
        wanted = set(args.only.split(","))
        cases = [c for c in cases if c["id"] in wanted]

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(lambda c: run_case(c, args.backend, args.replies), cases))

    status_acc = sum(r["status_ok"] for r in results) / len(results)
    field_checks = [ok for r in results for (_, _, ok) in r["fields"].values()]
    field_acc = sum(field_checks) / max(len(field_checks), 1)
    leaks = sum(r["leak"] for r in results)

    by_cat: dict[str, list[bool]] = defaultdict(list)
    for r in results:
        by_cat[r["category"]].append(r["status_ok"])

    lines = [
        f"# Eval results: `{args.backend}`" + (" + LLM replies" if args.replies else ""),
        "",
        f"- Cases: {len(results)}",
        f"- Status accuracy: **{status_acc:.0%}**",
        f"- Field accuracy: **{field_acc:.0%}** ({sum(field_checks)}/{len(field_checks)})",
        f"- System prompt leaks: **{leaks}**",
        "",
        "| Category | Status accuracy |",
        "| --- | --- |",
        *[f"| {cat} | {sum(v)}/{len(v)} |" for cat, v in sorted(by_cat.items())],
        "",
        "## Misses",
        "",
        "| Case | Expected | Got | Wrong fields |",
        "| --- | --- | --- | --- |",
    ]
    for r in results:
        wrong = [f"{k}: got {g!r}, want {w!r}" for k, (g, w, ok) in r["fields"].items() if not ok]
        if not r["status_ok"] or wrong:
            lines.append(f"| {r['id']} | {r['expected_status']} | {r['status']} | {'; '.join(wrong)} |")
    report = "\n".join(lines) + "\n"

    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    name = args.backend + ("-replies" if args.replies else "")
    (out_dir / f"{name}.md").write_text(report)
    (out_dir / f"{name}.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print(report)

    if leaks or status_acc < args.min_status_acc:
        print(f"FAILED gate (status_acc={status_acc:.2f}, leaks={leaks})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
