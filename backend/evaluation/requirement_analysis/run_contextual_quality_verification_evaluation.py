"""Evaluate the independent contextual dataset; AI-reviewed pilot only
unless the references have been genuinely human-approved.
Run from the backend directory.
"""
import argparse
import asyncio
import csv
import hashlib
import json
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATASET = BASE / "contextual_quality_independent_reviewed.csv"
RESULTS = BASE / "contextual_quality_verification_predictions.json"
TEMP = RESULTS.with_suffix(".json.tmp")
PROMPT = BASE.parent.parent / "modules" / "requirement_analysis" / "prompt.py"
TASK_FIELDS = {
    "conflict": "conflicting",
    "incompleteness": "incomplete",
    "potentially_missing": "potentially_missing",
    "ambiguity": "ambiguous",
}
FIELDS = list(TASK_FIELDS.values())
TASKS = set(TASK_FIELDS) | {"extraction", "normalization"}
HUMAN_STATUSES = {"HUMAN_APPROVED", "HUMAN_CHANGED"}


def load_dataset(allow_ai):
    with DATASET.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 30 or len({r["scenario_id"] for r in rows}) != 30:
        raise ValueError("Expected 30 unique scenarios.")
    for r in rows:
        sid = r["scenario_id"]
        status = r["review_status"].strip().upper()
        if status not in HUMAN_STATUSES and not (
            allow_ai and status == "AI_REVIEWED"
        ):
            raise ValueError(f"Unapproved reference: {sid} ({status})")
        if r["task"] not in TASKS:
            raise ValueError(f"Unknown task: {sid}")
        atoms = json.loads(r["expected_atomic_requirements"])
        phrases = json.loads(r["expected_preserved_phrases"])
        if not isinstance(atoms, list) or not atoms or not all(
            isinstance(a, str) and a.strip() for a in atoms
        ):
            raise ValueError(f"Invalid reference atoms: {sid}")
        if not isinstance(phrases, list) or not all(
            isinstance(p, str) and p.strip() for p in phrases
        ):
            raise ValueError(f"Invalid preservation phrases: {sid}")
        if any(r["expected_" + k] not in {"PRESENT", "ABSENT"} for k in FIELDS):
            raise ValueError(f"Invalid quality label: {sid}")
        task = r["task"]
        if task in TASK_FIELDS:
            if r["expected_outcome"] != r["expected_" + TASK_FIELDS[task]]:
                raise ValueError(f"Inconsistent target label: {sid}")
        elif task == "extraction":
            if int(r["expected_outcome"]) != len(atoms):
                raise ValueError(f"Inconsistent reference count: {sid}")
        elif r["expected_outcome"] != "PRESERVE" or not phrases:
            raise ValueError(f"Invalid normalization reference: {sid}")
    return rows


def promote_temp():
    for attempt in range(10):
        try:
            TEMP.replace(RESULTS)
            return
        except PermissionError:
            if attempt == 9:
                print(f"Checkpoint preserved at {TEMP}")
                raise
            print(f"File temporarily locked; retry {attempt + 1}/10")
            time.sleep(1)


def save(state):
    TEMP.write_text(json.dumps(state, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    promote_temp()


def load_state(rows):
    digest = hashlib.sha256(DATASET.read_bytes()).hexdigest()
    prompt_digest = hashlib.sha256(PROMPT.read_bytes()).hexdigest()
    implementation_files = sorted(PROMPT.parent.glob("*.py"))

    fingerprint = hashlib.sha256()

    for source_file in implementation_files:

        fingerprint.update(source_file.name.encode("utf-8"))

        fingerprint.update(
            hashlib.sha256(source_file.read_bytes()).digest()
        )

    implementation_digest = fingerprint.hexdigest()

    mode = ("AI_REVIEWED_PILOT" if any(
        r["review_status"].strip().upper() == "AI_REVIEWED" for r in rows
    ) else "HUMAN_REVIEWED_REFERENCES")
    state = {
        "dataset": DATASET.name,
        "dataset_sha256": digest,
        "prompt_sha256": prompt_digest,
        "implementation_sha256": implementation_digest,
        "review_mode": mode,
        "results": {},
    }
    ids = {r["scenario_id"] for r in rows}

    def read(path):
        checkpoint = json.loads(path.read_text(encoding="utf-8-sig"))
        for key in ("dataset", "dataset_sha256", "prompt_sha256", "implementation_sha256", "review_mode"):
            if checkpoint.get(key) != state[key]:
                raise RuntimeError(f"{key} changed: preserve old checkpoint.")
        if not isinstance(checkpoint.get("results"), dict):
            raise RuntimeError("Invalid checkpoint.")
        for sid, result in checkpoint["results"].items():
            if (sid not in ids or not isinstance(result, dict)
                    or result.get("scenario_id") != sid
                    or result.get("status") not in {"OK", "ERROR"}):
                raise RuntimeError(f"Invalid checkpoint result: {sid}")
        return checkpoint

    if RESULTS.exists():
        state = read(RESULTS)
    if TEMP.exists():
        recovered = read(TEMP)
        for sid, result in state["results"].items():
            if result["status"] == "OK" and recovered["results"].get(sid) != result:
                raise RuntimeError(f"Conflicting recovery for {sid}; files preserved.")
        promote_temp()
        state = recovered
        print("Recovered temporary checkpoint.")
    return state


def normalized(text):
    return " ".join(text.casefold().split())


def analyze_output(r, output):
    reqs = output["requirements"]
    expected = {k: r["expected_" + k] == "PRESENT" for k in FIELDS}
    flagged = {
        k: [q["requirement_id"] for q in reqs if q["quality_issues"][k]]
        for k in FIELDS
    }
    actual = {k: bool(flagged[k]) for k in FIELDS}
    atoms = json.loads(r["expected_atomic_requirements"])
    phrases = json.loads(r["expected_preserved_phrases"])
    texts = [q["normalized_statement"] for q in reqs]
    checks = {p: any(normalized(p) in normalized(t) for t in texts)
              for p in phrases}
    return {
        "status": "OK",
        "scenario_id": r["scenario_id"],
        "task": r["task"],
        "expected_flags": expected,
        "actual_flags": actual,
        "flagged_requirement_ids": flagged,
        "unexpected_positive_flags": [k for k in FIELDS if actual[k] and not expected[k]],
        "missed_flags": [k for k in FIELDS if expected[k] and not actual[k]],
        "expected_atomic_requirements": atoms,
        "extracted_count": len(reqs),
        "count_match": len(reqs) == len(atoms),
        "literal_phrase_checks": checks,
        "all_literal_phrases_present": all(checks.values()) if checks else None,
        "validation_valid": output.get("validation", {}).get("valid") is True,
        "semantic_review_status": "PENDING",
        "output": output,
    }


def metrics(results, field):
    tp = sum(r["expected_flags"][field] and r["actual_flags"][field] for r in results)
    tn = sum(not r["expected_flags"][field] and not r["actual_flags"][field] for r in results)
    fp = sum(not r["expected_flags"][field] and r["actual_flags"][field] for r in results)
    fn = sum(r["expected_flags"][field] and not r["actual_flags"][field] for r in results)
    def ratio(a, b):
        return round(a / b, 4) if b else None
    return {"TP": tp, "TN": tn, "FP": fp, "FN": fn,
            "accuracy": ratio(tp + tn, tp + tn + fp + fn),
            "precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn),
            "f1": ratio(2 * tp, 2 * tp + fp + fn)}


def print_summary(state):
    done = [r for r in state["results"].values() if r["status"] == "OK"]
    print(f"Completed: {len(done)}/30 | Review: {state['review_mode']}")
    if not done:
        return
    print("Valid responses:", sum(r["validation_valid"] for r in done), "/", len(done))
    print("All-scenario flag metrics (0-1; null = undefined):")
    for k in FIELDS:
        print(k, json.dumps(metrics(done, k)))
    print("Designated target metrics:")
    for task, k in TASK_FIELDS.items():
        target = [r for r in done if r["task"] == task]
        if target:
            print(task, json.dumps(metrics(target, k)))
    extraction = [r for r in done if r["task"] == "extraction"]
    if extraction:
        print("Extraction count matches:",
              sum(r["count_match"] for r in extraction), "/", len(extraction))
    normalization = [r for r in done if r["task"] == "normalization"]
    if normalization:
        print("Normalization literal phrase checks:",
              sum(r["all_literal_phrases_present"] is True for r in normalization),
              "/", len(normalization))
    print("Unexpected positive flags:",
          sum(len(r["unexpected_positive_flags"]) for r in done))
    print("Semantic matching and human adjudication remain pending.")
    print("Results:", RESULTS)


async def run(args):
    rows = load_dataset(args.allow_ai_reviewed)
    print(f"Dataset validation passed: {len(rows)} scenarios.")
    if args.validate_only:
        return
    state = load_state(rows)
    if args.summary_only:
        print_summary(state)
        return
    pending = [r for r in rows if state["results"].get(
        r["scenario_id"], {}).get("status") != "OK"]
    if args.limit is not None:
        pending = pending[:args.limit]
    if not pending:
        print_summary(state)
        return

    from modules.requirement_analysis.schemas import (
        RequirementAnalysisRequest, ProjectContext,
    )
    from modules.requirement_analysis.service import RequirementAnalysisService
    service = RequirementAnalysisService()
    for r in pending:
        sid = r["scenario_id"]
        print(f"\n=== {sid} ({r['task']}) ===")
        context = r["context_notes"].strip()
        try:
            # Reference labels are deliberately NOT sent to the service.
            request = RequirementAnalysisRequest(
                project_id=f"V5A-PROMPTV2-VERIFICATION-{sid}",
                raw_description=r["raw_description"],
                project_context=ProjectContext(
                    domain=r["domain"], constraints=[context] if context else [],
                ),
            )
            response = await service.analyze(request)
            result = analyze_output(r, response.model_dump(mode="json"))
            print("Expected flags:", result["expected_flags"])
            print("Actual flags:", result["actual_flags"])
            print("Extraction count match:", result["count_match"])
            print("Literal phrase checks:", result["literal_phrase_checks"])
            print("Validation:", result["validation_valid"])
        except Exception as exc:
            result = {"scenario_id": sid, "status": "ERROR", "error": str(exc)}
            print(f"ERROR: {type(exc).__name__}: {exc}")
        state["results"][sid] = result
        save(state)
        print(f"Saved: {sum(v['status'] == 'OK' for v in state['results'].values())}/30")
        if result["status"] != "OK":
            break
    print_summary(state)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--allow-ai-reviewed", action="store_true",
                        help="Permit the preliminary AI-reviewed pilot.")
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--summary-only", action="store_true")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    asyncio.run(run(args))
