"""Score the intent extractor against the labeled cases in evaluation/intent/cases.jsonl.

    python -m scripts.eval_intent                 # real model calls (uses LLM_PROVIDER / LLM_MODEL / LLM_API_KEY)
    python -m scripts.eval_intent --runs 3        # repeat each case to see how stable the answers are
    python -m scripts.eval_intent --only food-05 follow-03

Lines starting with // and /* ... */ blocks in the cases file are comments.

Each case lists the fields it expects. Fields it doesn't list must come back empty (not mentioned),
so the model is also penalized for guessing. "*" means "don't check this field".

food_preference is scored by what it matches in the dataset, not by the exact word: "coffee" and
"coffee_shop" both reach the same places, so both pass. A field the extractor doesn't have yet
(e.g. service_type) or an intent it can't output fails and is reported as unsupported.

In a follow-up, repeating a value from the previous request counts as "not mentioned" (same result
after the merge).

Results go to evaluation/results/<prompt version>-<model>-<time>.json and a .md summary next to it.
"""

import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, get_args

from app.core.config import get_settings
from app.schemas.chat import Constraints, ExtractedIntent
from app.schemas.recommendation import Intent
from app.services.llm import prompts
from app.services.llm.intent_extractor import IntentExtractor, LLMError, get_intent_extractor
from app.services.recommendation.ranker import _expand, _normalize

_ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = Path(os.environ.get("EVAL_DIR", _ROOT / "evaluation"))
DATA_DIR = Path(os.environ.get("DATA_DIR", _ROOT / "data"))

ANY = "*"
# Expected value when a case doesn't list the field ("not mentioned").
DEFAULTS: dict[str, Any] = {
    "follow_up_action": "new_request",
    "budget": None,
    "available_time_minutes": None,
    "food_preference": None,
    "service_type": None,
    "transportation": "unknown",
    "open_now": None,
    "accessibility_requirements": None,
    "location_reference": None,
    "remove_constraints": None,
    "prefer_closer": None,
    "clarification": False,
}
SUPPORTED_INTENTS = set(get_args(Intent))


def load_cases(path: Path) -> list[dict[str, Any]]:
    """One JSON object per line. Blank lines, `// comment` lines and `/* ... */` blocks are skipped."""
    cases, in_block = [], False
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if in_block:
            in_block = "*/" not in stripped
            continue
        if stripped.startswith("/*"):
            in_block = "*/" not in stripped
            continue
        if not stripped or stripped.startswith("//"):
            continue
        cases.append(json.loads(stripped))
    return cases


def load_vocabulary(path: Path) -> set[str]:
    """Normalized cuisine and amenity values in the dataset: what a food preference can match."""
    vocab: set[str] = set()
    for record in json.loads(path.read_text(encoding="utf-8")):
        attributes = record.get("attributes") or {}
        vocab |= {_normalize(c) for c in attributes.get("cuisine", [])}
        if attributes.get("amenity"):
            vocab.add(_normalize(attributes["amenity"]))
    return vocab


def _resolve(terms: list[str], vocab: set[str]) -> set[str]:
    return set().union(*(_expand(t) for t in terms)) & vocab if terms else set()


def preference_matches(predicted: list[str] | None, expected: list[str] | None, vocab: set[str]) -> bool:
    """Every predicted term must reach the expected dataset tags, and at least one must hit.
    Terms with no match in the dataset ("sushi") are compared as normalized words instead."""
    predicted, expected = predicted or [], expected or []
    if not expected:
        return not predicted
    want = _resolve(expected, vocab)
    if not want:
        return {_normalize(t) for t in predicted} == {_normalize(t) for t in expected}
    got = _resolve(predicted, vocab)
    # A predicted term that reaches nothing in the dataset is useless to the ranker.
    useless = [t for t in predicted if not _resolve([t], vocab)]
    return bool(got) and got <= want and not useless


def _field_value(result: ExtractedIntent, field: str) -> Any:
    if field == "clarification":
        return result.clarification_question is not None
    return getattr(result, field)


def field_matches(field: str, predicted: Any, expected: Any, vocab: set[str]) -> bool:
    if field == "food_preference":
        return preference_matches(predicted, expected, vocab)
    if field in ("open_now", "prefer_closer"):  # null and false both mean "not asked for"
        return bool(predicted) == bool(expected)
    if field in ("accessibility_requirements", "remove_constraints"):
        return set(predicted or []) == set(expected or [])
    if field == "budget":
        return (predicted is None) == (expected is None) and (expected is None or abs(predicted - expected) < 0.01)
    if field == "location_reference":
        p = None if predicted in (None, "current_location") else predicted.casefold()
        e = None if expected in (None, "current_location") else expected.casefold()
        return p == e or (p is not None and e is not None and (e in p or p in e))
    return predicted == expected


def score_case(case: dict[str, Any], result: ExtractedIntent | None, vocab: set[str]) -> dict[str, Any]:
    """Returns {"passed", "fields": {field: ok}, "unsupported": [...], "error"}."""
    expected = {**DEFAULTS, **case["expected"]}
    fields: dict[str, bool] = {}
    unsupported: list[str] = []
    for field, want in expected.items():
        if want == ANY:
            continue
        if field == "intent" and want not in SUPPORTED_INTENTS:
            unsupported.append(f"intent={want}")
            fields[field] = False
            continue
        if field not in DEFAULTS and field != "intent" and field not in ExtractedIntent.model_fields:
            unsupported.append(field)
            fields[field] = False
            continue
        if result is None:
            fields[field] = False
            continue
        got = _field_value(result, field)
        # Repeating an earlier value in a follow-up changes nothing after the merge: count it as "not mentioned".
        if field not in case["expected"] and got is not None and (case.get("previous") or {}).get(field) == got:
            got = None
        fields[field] = field_matches(field, got, want, vocab)
    return {"passed": result is not None and all(fields.values()), "fields": fields, "unsupported": unsupported}


def _run_one(extractor: IntentExtractor, case: dict[str, Any]) -> tuple[ExtractedIntent | None, str | None]:
    previous = Constraints.model_validate(case["previous"]) if case.get("previous") else None
    try:
        return extractor.extract(case["message"], previous), None
    except LLMError as exc:
        return None, f"{type(exc).__name__}: {exc}"


def _pct(n: int, d: int) -> str:
    return f"{n}/{d} ({100 * n / d:.0f}%)" if d else "-"


def summarize(rows: list[dict[str, Any]], meta: dict[str, Any]) -> str:
    total = len(rows)
    passed = sum(r["passed"] for r in rows)
    supported = [r for r in rows if not r["unsupported"]]
    lines = [
        f"# Intent eval: {meta['prompt_version']} / {meta['model']}",
        "",
        f"{meta['timestamp']} · {meta['cases']} cases × {meta['runs']} run(s)",
        "",
        f"- **All cases:** {_pct(passed, total)}",
        f"- **Cases the current schema can express:** {_pct(sum(r['passed'] for r in supported), len(supported))}",
        "",
        "| Field | Correct |",
        "| --- | --- |",
    ]
    per_field: dict[str, list[bool]] = defaultdict(list)
    for r in rows:
        for field, ok in r["fields"].items():
            per_field[field].append(ok)
    for field in sorted(per_field):
        oks = per_field[field]
        lines.append(f"| {field} | {_pct(sum(oks), len(oks))} |")

    # Category is the case id without its number: "food-05" -> "food".
    lines += ["", "| Category | Passed |", "| --- | --- |"]
    per_category: dict[str, list[bool]] = defaultdict(list)
    for r in rows:
        per_category[r["id"].rsplit("-", 1)[0]].append(r["passed"])
    for category in sorted(per_category):
        oks = per_category[category]
        lines.append(f"| {category} | {_pct(sum(oks), len(oks))} |")

    failures = [r for r in rows if not r["passed"]]
    if failures:
        lines += ["", "## Failures", "", "| Case | Message | Wrong fields | Got |", "| --- | --- | --- | --- |"]
        for r in failures:
            wrong = [f for f, ok in r["fields"].items() if not ok]
            got = r["error"] or json.dumps(
                {f: r["predicted"].get(f if f != "clarification" else "clarification_question") for f in wrong}
            )
            label = ", ".join(wrong) + (f" (unsupported: {', '.join(r['unsupported'])})" if r["unsupported"] else "")
            lines.append(f"| {r['id']} | {r['message']} | {label} | `{got}` |")
    return "\n".join(lines) + "\n"


def _extracted(predicted: dict[str, Any]) -> dict[str, Any]:
    """Only the entities the model filled: drop null, "unknown", false and empty lists."""
    return {k: v for k, v in predicted.items() if v not in (None, "unknown", False, [])}


def write_csv(rows: list[dict[str, Any]], path: Path) -> None:
    """One line per run: input, model output, expected output, PASS/FAIL. Last line is the total."""
    with path.open("w", newline="", encoding="utf-8-sig") as f:  # -sig so Excel reads UTF-8
        writer = csv.writer(f)
        writer.writerow(["input", "model_output", "expected_output", "result"])
        for r in rows:
            output = r["error"] or json.dumps(_extracted(r["predicted"]))
            writer.writerow([r["message"], output, json.dumps(r["expected"]), "PASS" if r["passed"] else "FAIL"])
        passed = sum(r["passed"] for r in rows)
        writer.writerow(["TOTAL", "", "", f"{passed}/{len(rows)}"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cases", type=Path, default=EVAL_DIR / "intent" / "cases.jsonl")
    parser.add_argument("--runs", type=int, default=1, help="Times to run each case")
    parser.add_argument("--only", nargs="*", help="Case ids to run")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--no-save", action="store_true", help="Print the summary only")
    args = parser.parse_args()

    cases = load_cases(args.cases)
    if args.only:
        cases = [c for c in cases if c["id"] in set(args.only)]
    data_file = DATA_DIR / "processed" / "locations_verified.json"
    if not data_file.exists():
        data_file = DATA_DIR / "processed" / "locations.json"
    vocab = load_vocabulary(data_file)
    extractor = get_intent_extractor()

    jobs = [case for case in cases for _ in range(args.runs)]
    with ThreadPoolExecutor(args.workers) as pool:
        outputs = list(pool.map(lambda c: _run_one(extractor, c), jobs))

    rows = []
    for case, (result, error) in zip(jobs, outputs, strict=True):
        scored = score_case(case, result, vocab)
        rows.append({
            "id": case["id"], "message": case["message"], "tags": case.get("tags", []),
            "expected": case["expected"], "predicted": result.model_dump() if result else {}, "error": error,
            **scored,
        })  # fmt: skip

    now = datetime.now()
    meta = {
        "prompt_version": prompts.PROMPT_VERSION,
        "provider": get_settings().llm_provider,
        "model": get_settings().llm_model,
        "timestamp": now.isoformat(timespec="seconds"),
        "cases": len(cases),
        "runs": args.runs,
    }
    summary = summarize(rows, meta)
    sys.stdout.buffer.write(summary.encode("utf-8"))
    if not args.no_save:
        out_dir = EVAL_DIR / "results"
        out_dir.mkdir(parents=True, exist_ok=True)
        stem = f"{meta['prompt_version']}-{meta['model']}-{now:%Y%m%d-%H%M%S}".replace(":", "-")
        (out_dir / f"{stem}.json").write_text(json.dumps({"meta": meta, "rows": rows}, indent=2), encoding="utf-8")
        (out_dir / f"{stem}.md").write_text(summary, encoding="utf-8")
        write_csv(rows, out_dir / f"{stem}.csv")
        print(f"\nSaved {out_dir / stem}.json, .md and .csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
