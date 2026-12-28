"""Run reviewed contextual evaluation scenarios against the existing pipeline.

Run from backend: python -m evaluation.requirement_analysis.run_contextual_quality_evaluation --limit 6
Expected outcomes are never passed to the service.
"""
import argparse
import asyncio
import csv
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATASET = BASE / "contextual_quality_evaluation_candidate_reviewd.csv"
RESULTS = BASE / "contextual_quality_v5_a_predictions.json"
TASK_FIELDS = {
    "conflict": "conflicting",
    "incompleteness": "incomplete",
    "potentially_missing": "potentially_missing",
    "ambiguity": "ambiguous",
}

def load_dataset():
    contents = DATASET.read_bytes()
    digest = hashlib.sha256(contents).hexdigest()
    with DATASET.open(encoding="utf-8-sig", newline="") as f:
        records = list(csv.DictReader(f))
    if len(records) != 30 or len({r["scenario_id"] for r in records}) != 30:
        raise ValueError("Expected 30 scenarios with unique IDs.")
    for r in records:
        if r["review_status"].strip().upper() not in {
            "REVIEWED", "HUMAN_APPROVED", "HUMAN_CHANGED"
        }:
            raise ValueError(f"Unreviewed scenario: {r['scenario_id']}")
        if r["task"] == "extraction":
            atoms = json.loads(r["expected_atomic_requirements"])
            if len(atoms) != int(r["expected_outcome"]):
                raise ValueError(f"Reference count mismatch: {r['scenario_id']}")
        elif r["task"] not in TASK_FIELDS or r["expected_outcome"] not in {"PRESENT", "ABSENT"}:
            raise ValueError(f"Invalid task or outcome: {r['scenario_id']}")
    return records, digest

def save(state):
    temp = RESULTS.with_suffix(".json.tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(RESULTS)

async def run(limit):
    records, digest = load_dataset()
    if RESULTS.exists():
        state = json.loads(RESULTS.read_text(encoding="utf-8"))
        if state["dataset_sha256"] != digest:
            raise RuntimeError("Dataset changed since the saved run. Preserve results and use a new output filename.")
    else:
        state = {"dataset": DATASET.name, "dataset_sha256": digest,
                 "results": {}, "method": "V5-A contextual pipeline; manual semantic adjudication required"}
    pending = [r for r in records if state["results"].get(r["scenario_id"], {}).get("status") != "OK"]
    if limit is not None:
        pending = pending[:limit]
    print(f"Total scenarios: {len(records)}")
    print(f"Previously completed: {sum(v['status']=='OK' for v in state['results'].values())}")
    print(f"Scenarios selected for this run: {len(pending)}")
    if not pending:
        print("Nothing to process.")
        return

    from modules.requirement_analysis.schemas import RequirementAnalysisRequest, ProjectContext
    from modules.requirement_analysis.service import RequirementAnalysisService

    service = RequirementAnalysisService()
    for r in pending:
        sid = r["scenario_id"]
        print(f"\n========== {sid} ({r['task']}) ==========")
        context = r["context_notes"].strip()
        request = RequirementAnalysisRequest(
            project_id=f"V5A-{sid}",
            raw_description=r["raw_description"],
            project_context=ProjectContext(
                domain=r["domain"],
                constraints=[context] if context else [],
            ),
        )
        try:
            response = await service.analyze(request)
            output = response.model_dump(mode="json")
            reqs = output["requirements"]
            field = TASK_FIELDS.get(r["task"])
            flagged = [q["requirement_id"] for q in reqs
                       if field and q["quality_issues"].get(field, False)]
            result = {"status": "OK", "scenario_id": sid, "task": r["task"],
                      "expected_outcome": r["expected_outcome"],
                      "extracted_count": len(reqs), "flagged_requirement_ids": flagged,
                      "flag_present": bool(flagged) if field else None,
                      "output": output}
            print(f"Extracted: {len(reqs)}")
            if field:
                print(f"Flagged {field}: {flagged}")
                print("Expected target:", r["expected_outcome"], "| automatic flag:", bool(flagged))
            else:
                print("Expected extraction count:", r["expected_outcome"])
            print("Validation:", output["validation"])
        except Exception as exc:
            print(f"ERROR: {type(exc).__name__}: {exc}")
            result = {"status": "ERROR", "scenario_id": sid, "task": r["task"],
                      "error": str(exc)}
        state["results"][sid] = result
        save(state)
        if result["status"] != "OK":
            print("Stopped safely. Run again later to retry unfinished scenarios.")
            break

    done = sum(v["status"] == "OK" for v in state["results"].values())
    print("\n========== PROGRESS ==========")
    print(f"Completed: {done}/{len(records)}")
    print("Results:", RESULTS)
    print("Flags and counts are preliminary; target issue and semantic extraction must be reviewed.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="Maximum unfinished scenarios to run")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    asyncio.run(run(args.limit))
