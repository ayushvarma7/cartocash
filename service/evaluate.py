"""Score the agent on the 30 questions.

  python -m service.evaluate --check-gold        no model: each gold spec equals its reference SQL
  python -m service.evaluate --mode metrics      the agent, MetricFlow only
  python -m service.evaluate --mode sql          the free text-to-SQL comparison
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))

from record import save_json  # noqa: E402
from service.agent import answer, answer_sql, provider, to_spec  # noqa: E402
from service.query import Runner  # noqa: E402
from service.questions import QUESTIONS  # noqa: E402

import duckdb  # noqa: E402


def _same(expected, got) -> bool:
    if isinstance(expected, str):
        return str(got).lower().startswith(expected.lower())
    if hasattr(expected, "isoformat"):
        return str(got).startswith(expected.isoformat())
    try:
        return math.isclose(float(expected), float(got), rel_tol=1e-4, abs_tol=1e-6)
    except (TypeError, ValueError):
        return False


def matches(reference: list[tuple], rows: list[dict]) -> bool:
    """Same number of rows, and every reference row appears in one of them. Extra columns are ok."""
    if len(reference) != len(rows):
        return False
    left = [list(row.values()) for row in rows]
    for wanted in reference:
        for i, values in enumerate(left):
            if all(any(_same(cell, value) for value in values) for cell in wanted):
                del left[i]
                break
        else:
            return False
    return True


def score(item: dict, result: dict, reference: list[tuple] | None) -> str:
    if item["sql"] is None:
        # only an explicit refusal counts: a broken reply must not score as good judgement
        if result["status"] == "refused":
            return "correct_refusal"
        return "answered_unanswerable" if result["status"] == "answered" else "rejected_request"
    if result["status"] != "answered":
        return "false_refusal" if result["status"] == "refused" else "rejected_request"
    return "correct" if matches(reference, result["rows"]) else "wrong_answer"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["metrics", "sql"], default="metrics")
    parser.add_argument("--check-gold", action="store_true")
    args = parser.parse_args()
    runner = Runner()
    with duckdb.connect(str(runner.db), read_only=True) as con:
        references = [con.execute(i["sql"]).fetchall() if i["sql"] else None for i in QUESTIONS]

    if args.check_gold:
        bad = [i["question"] for i, ref in zip(QUESTIONS, references, strict=True)
               if i["sql"] and not matches(ref, runner.run(to_spec(dict(i["spec"]))))]
        answerable = sum(1 for i in QUESTIONS if i["sql"])
        save_json("agent_gold_check.json", {
            "questions": len(QUESTIONS), "answerable": answerable,
            "unanswerable": len(QUESTIONS) - answerable,
            "gold_specs_matching_reference_sql": answerable - len(bad), "mismatches": bad,
            "note": "No model involved. This checks the answer key, not the agent."})
        print(f"{answerable - len(bad)}/{answerable} gold specs match; mismatches: {bad}")
        sys.exit(1 if bad else 0)

    label, model = provider()
    records = []
    for item, reference in zip(QUESTIONS, references, strict=True):
        result = (answer(item["question"], model, runner) if args.mode == "metrics"
                  else answer_sql(item["question"], model, str(runner.db)))
        outcome = score(item, result, reference)
        records.append({"question": item["question"], "outcome": outcome,
                        "status": result["status"], "reason": result.get("reason"),
                        "request": result.get("query") or result.get("sql")})
        print(f"{outcome:22} {item['question']}")
    counts = Counter(r["outcome"] for r in records)
    good = counts["correct"] + counts["correct_refusal"]
    name = "".join(c if c.isalnum() else "-" for c in label)
    save_json(f"agent_eval_{args.mode}_{name}.json", {
        "model": label, "mode": args.mode, "questions": len(records), "correct_or_refused": good,
        "outcomes": dict(counts), "records": records})
    print(f"{good}/{len(records)} correct or correctly refused")


if __name__ == "__main__":
    main()
