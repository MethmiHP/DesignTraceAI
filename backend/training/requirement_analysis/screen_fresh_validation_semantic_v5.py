import csv
import json
import re
from pathlib import Path
from collections import Counter

from sentence_transformers import SentenceTransformer, util


DATA_DIR = Path(__file__).resolve().parent / "prepared_data"

INPUT_FILE = (
    DATA_DIR / "E24_NFR_V5_Updated_Lexical_Screening.csv"
)

OUTPUT_FILE = (
    DATA_DIR / "E25_NFR_V5_Semantic_Validation_Screening.csv"
)

SIMILARITY_THRESHOLD = 0.80
LEXICAL_THRESHOLD = 0.75

REQUIRED_FILES = [
    "nfr_category_train_optimized_v4.json",
    "nfr_category_train_optimized_v5.json",
    "nfr_category_augmentation.json",
    "nfr_category_validation.json",
    "nfr_category_validation_reviewed_v2.json",
    "nfr_category_test.json",
]


def normalize(text):

    text = text.lower()

    text = re.sub(
        r"\s+for scenario \d+\.",
        ".",
        text
    )

    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


print("\n========== V5 SEMANTIC VALIDATION SCREENING ==========")

# Check required datasets

missing_files = [
    name for name in REQUIRED_FILES
    if not (DATA_DIR / name).exists()
]

if missing_files:

    raise FileNotFoundError(
        f"Required datasets missing: {missing_files}"
    )


# Load historical datasets

reference_records = {}

historical_files = sorted(
    DATA_DIR.glob("nfr_category_*.json")
)

for file_path in historical_files:

    # Do not include future fresh validation files
    if "fresh" in file_path.name.lower():
        continue

    with open(file_path, encoding="utf-8-sig") as f:
        records = json.load(f)

    if not isinstance(records, list):
        continue

    loaded = 0

    for record in records:

        if not isinstance(record, dict):
            continue

        text = record.get("text", "")

        if not text:
            continue

        key = normalize(text)

        if not key:
            continue

        if key not in reference_records:

            reference_records[key] = {
                "text": text,
                "sources": set()
            }

        reference_records[key]["sources"].add(
            file_path.name
        )

        loaded += 1

    print(f"Loaded {file_path.name}: {loaded}")


references = list(reference_records.values())

reference_texts = [
    record["text"]
    for record in references
]

print(
    "\nUnique historical requirements:",
    len(reference_texts)
)


# Load external validation candidates

with open(
    INPUT_FILE,
    encoding="utf-8-sig",
    newline=""
) as f:

    reader = csv.DictReader(f)
    all_candidates = list(reader)
    original_fields = list(reader.fieldnames)


print(
    "Total external candidates:",
    len(all_candidates)
)


# Filter normalized overlaps and lexical flags

candidates = []

excluded_exact = 0
excluded_lexical = 0
excluded_invalid = 0

for record in all_candidates:

    text = record["Requirement"].strip()

    if not text:

        excluded_invalid += 1
        continue

    if normalize(text) in reference_records:

        excluded_exact += 1
        continue

    try:

        lexical_score = float(
            record["Max lexical similarity"]
        )

    except (ValueError, TypeError):

        excluded_invalid += 1
        continue

    if lexical_score >= LEXICAL_THRESHOLD:

        excluded_lexical += 1
        continue

    candidates.append(record)


print("\n========== INITIAL FILTERING ==========")

print("Normalized overlaps excluded:", excluded_exact)
print("Lexical candidates excluded:", excluded_lexical)
print("Invalid candidates excluded:", excluded_invalid)
print("Candidates for semantic screening:", len(candidates))


if not candidates or not references:

    raise ValueError(
        "No candidates or reference requirements available."
    )


# Load pretrained sentence transformer

print("\nLoading sentence transformer...")

model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2"
)


# Generate embeddings

print("\nEncoding historical requirements...")

reference_embeddings = model.encode(
    reference_texts,
    convert_to_tensor=True,
    normalize_embeddings=True,
    show_progress_bar=True
)


print("\nEncoding external candidates...")

candidate_embeddings = model.encode(
    [
        record["Requirement"]
        for record in candidates
    ],
    convert_to_tensor=True,
    normalize_embeddings=True,
    show_progress_bar=True
)


# Find nearest historical requirement

print("\nCalculating semantic similarities...")

similarity_matrix = util.cos_sim(
    candidate_embeddings,
    reference_embeddings
)

max_scores, nearest_indices = similarity_matrix.max(dim=1)

results = []

status_counts = Counter()
category_counts = Counter()


for i, record in enumerate(candidates):

    score = float(max_scores[i].item())
    nearest_index = int(nearest_indices[i].item())

    nearest = references[nearest_index]

    if score >= SIMILARITY_THRESHOLD:

        status = "Review - Potential semantic overlap"

    else:

        status = "Passed initial semantic screening"

        label = record.get(
            "Preliminary label",
            "Unclassified"
        ).strip()

        category_counts[label or "Unclassified"] += 1

    status_counts[status] += 1

    updated_record = dict(record)

    updated_record.update({

        "Max semantic similarity": round(score, 4),

        "Nearest reference sources": "; ".join(
            sorted(nearest["sources"])
        ),

        "Semantic screening status": status,

        "Final label": "",

        "Final decision": "Pending review",

        "Label verification": "Pending human verification"

    })

    results.append(updated_record)


# Sort by semantic similarity

results.sort(
    key=lambda x: x["Max semantic similarity"],
    reverse=True
)


# Save audit file

additional_fields = [
    "Max semantic similarity",
    "Nearest reference sources",
    "Semantic screening status",
    "Final label",
    "Final decision",
    "Label verification"
]

fieldnames = list(
    dict.fromkeys(
        original_fields + additional_fields
    )
)

with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:

    writer = csv.DictWriter(
        f,
        fieldnames=fieldnames
    )

    writer.writeheader()
    writer.writerows(results)


# Print results

print("\n========== SEMANTIC SCREENING RESULTS ==========")

print("Similarity threshold:", SIMILARITY_THRESHOLD)

print("Total candidates screened:", len(results))

for status, count in status_counts.items():

    print(f"{status}: {count}")


print("\n========== PRELIMINARY CATEGORY DISTRIBUTION ==========")

for label, count in sorted(category_counts.items()):

    print(f"{label}: {count}")


print("\nAudit file saved to:")

print(OUTPUT_FILE)

print("\nNo original datasets were modified.")

print("No final validation records have been selected.")

print("\n========== SCREENING COMPLETED ==========")