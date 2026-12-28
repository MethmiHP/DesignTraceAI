"""
Run contextual evaluation using the improved Gemini Prompt V2.

Supports batch execution, checkpoint recovery,
Windows file-lock retry, and resuming unfinished scenarios.
"""

import argparse
import asyncio
import csv
import hashlib
import json
import time
from pathlib import Path


BASE = Path(__file__).resolve().parent

DATASET = BASE / "contextual_quality_evaluation_candidate_reviewd.csv"

RESULTS = BASE / "contextual_quality_v5_a_prompt_v2_predictions.json"

TEMP_RESULTS = RESULTS.with_suffix(".json.tmp")

MAX_SAVE_RETRIES = 10

TASK_FIELDS = {
    "conflict": "conflicting",
    "incompleteness": "incomplete",
    "potentially_missing": "potentially_missing",
    "ambiguity": "ambiguous",
}


def load_dataset():

    contents = DATASET.read_bytes()
    digest = hashlib.sha256(contents).hexdigest()

    with DATASET.open(
        encoding="utf-8-sig",
        newline=""
    ) as f:
        records = list(csv.DictReader(f))

    if len(records) != 30 or len(
        {r["scenario_id"] for r in records}
    ) != 30:

        raise ValueError(
            "Expected 30 scenarios with unique IDs."
        )

    for r in records:

        if r["review_status"].strip().upper() not in {
            "REVIEWED",
            "HUMAN_APPROVED",
            "HUMAN_CHANGED"
        }:

            raise ValueError(
                f"Unreviewed scenario: {r['scenario_id']}"
            )

        if r["task"] == "extraction":

            atoms = json.loads(
                r["expected_atomic_requirements"]
            )

            if len(atoms) != int(r["expected_outcome"]):

                raise ValueError(
                    f"Reference count mismatch: {r['scenario_id']}"
                )

        elif (
            r["task"] not in TASK_FIELDS
            or r["expected_outcome"] not in {
                "PRESENT", "ABSENT"
            }
        ):

            raise ValueError(
                f"Invalid task or outcome: {r['scenario_id']}"
            )

    return records, digest


def count_completed(state):

    return sum(
        v.get("status") == "OK"
        for v in state["results"].values()
    )


def replace_checkpoint():

    for attempt in range(MAX_SAVE_RETRIES):

        try:

            TEMP_RESULTS.replace(RESULTS)
            return

        except PermissionError:

            if attempt == MAX_SAVE_RETRIES - 1:

                print(
                    "Unable to replace the results file."
                )

                print(
                    "Temporary checkpoint preserved:",
                    TEMP_RESULTS
                )

                raise

            print(
                f"File temporarily locked. "
                f"Retrying ({attempt + 1}/{MAX_SAVE_RETRIES})..."
            )

            time.sleep(1)


def save(state):

    TEMP_RESULTS.write_text(
        json.dumps(
            state,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    replace_checkpoint()


def read_checkpoint(path, digest, valid_ids):

    state = json.loads(
        path.read_text(encoding="utf-8-sig")
    )

    if state.get("dataset_sha256") != digest:

        raise RuntimeError(
            f"Dataset checksum mismatch: {path.name}"
        )

    if state.get("dataset") != DATASET.name:

        raise RuntimeError(
            f"Dataset filename mismatch: {path.name}"
        )

    if not isinstance(state.get("results"), dict):

        raise RuntimeError(
            f"Invalid checkpoint: {path.name}"
        )

    for sid, result in state["results"].items():

        if sid not in valid_ids:

            raise RuntimeError(
                f"Unknown scenario ID: {sid}"
            )

        if (
            not isinstance(result, dict)
            or result.get("scenario_id") != sid
            or result.get("status") not in {"OK", "ERROR"}
        ):

            raise RuntimeError(
                f"Invalid checkpoint result: {sid}"
            )

    return state


def load_state(records, digest):

    valid_ids = {
        r["scenario_id"] for r in records
    }

    state = None

    if RESULTS.exists():

        state = read_checkpoint(
            RESULTS,
            digest,
            valid_ids
        )

        print(
            f"Existing checkpoint: "
            f"{count_completed(state)} completed scenarios."
        )

    # Recover results from an interrupted save
    if TEMP_RESULTS.exists():

        print("Temporary checkpoint detected.")

        recovered_state = read_checkpoint(
            TEMP_RESULTS,
            digest,
            valid_ids
        )

        if state is not None:

            for sid, result in state["results"].items():

                if result.get("status") == "OK":

                    if recovered_state["results"].get(sid) != result:

                        raise RuntimeError(
                            f"Temporary checkpoint conflicts with "
                            f"completed result: {sid}. "
                            "Both files have been preserved."
                        )

        print(
            f"Recovering {count_completed(recovered_state)} "
            "completed scenarios..."
        )

        replace_checkpoint()

        state = recovered_state

        print("Temporary checkpoint recovered successfully.")

    if state is None:

        state = {
            "dataset": DATASET.name,
            "dataset_sha256": digest,
            "results": {},
            "method": (
                "V5-A contextual pipeline with improved "
                "Gemini prompt V2; "
                "manual semantic adjudication required"
            )
        }

    return state


async def run(limit):

    records, digest = load_dataset()

    state = load_state(records, digest)

    pending = [
        r for r in records
        if state["results"].get(
            r["scenario_id"], {}
        ).get("status") != "OK"
    ]

    if limit is not None:

        pending = pending[:limit]

    print(f"\nTotal scenarios: {len(records)}")

    print(
        f"Previously completed: {count_completed(state)}"
    )

    print(
        f"Scenarios selected for this run: {len(pending)}"
    )

    if not pending:

        print("Nothing to process.")
        return

    from modules.requirement_analysis.schemas import (
        RequirementAnalysisRequest,
        ProjectContext,
    )

    from modules.requirement_analysis.service import (
        RequirementAnalysisService,
    )

    service = RequirementAnalysisService()

    for r in pending:

        sid = r["scenario_id"]

        print(
            f"\n========== {sid} ({r['task']}) =========="
        )

        context = r["context_notes"].strip()

        request = RequirementAnalysisRequest(

            project_id=f"V5A-PROMPTV2-{sid}",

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

            flagged = [
                q["requirement_id"]
                for q in reqs
                if field and q["quality_issues"].get(
                    field, False
                )
            ]

            result = {

                "status": "OK",

                "scenario_id": sid,

                "task": r["task"],

                "expected_outcome": r["expected_outcome"],

                "extracted_count": len(reqs),

                "flagged_requirement_ids": flagged,

                "flag_present": (
                    bool(flagged) if field else None
                ),

                "output": output,

            }

            print(f"Extracted: {len(reqs)}")

            if field:

                print(f"Flagged {field}: {flagged}")

                print(
                    "Expected target:",
                    r["expected_outcome"],
                    "| automatic flag:",
                    bool(flagged)
                )

            else:

                print(
                    "Expected extraction count:",
                    r["expected_outcome"]
                )

            print(
                "Validation:",
                output["validation"]
            )

        except Exception as exc:

            print(
                f"ERROR: {type(exc).__name__}: {exc}"
            )

            result = {

                "status": "ERROR",

                "scenario_id": sid,

                "task": r["task"],

                "error": str(exc),

            }

        state["results"][sid] = result

        try:

            save(state)

        except PermissionError:

            print(
                "Stopped safely because the results "
                "file is locked."
            )

            print(
                "Run again after releasing the file lock."
            )

            return

        print(
            f"Checkpoint saved: "
            f"{count_completed(state)}/{len(records)}"
        )

        if result["status"] != "OK":

            print(
                "Stopped safely. Run again later "
                "to retry unfinished scenarios."
            )

            break

    print("\n========== PROGRESS ==========")

    print(
        f"Completed: {count_completed(state)}/{len(records)}"
    )

    print("Results:", RESULTS)

    print(
        "Flags and counts are preliminary; "
        "target issue and semantic extraction "
        "must be reviewed."
    )


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum unfinished scenarios to run"
    )

    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:

        parser.error("--limit must be positive")

    asyncio.run(run(args.limit))