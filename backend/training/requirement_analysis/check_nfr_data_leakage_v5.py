import json
import re
from pathlib import Path
from collections import Counter

DATA_DIR = Path(__file__).resolve().parent / "prepared_data"


def load_data(filename):
    with open(DATA_DIR / filename, encoding="utf-8") as f:
        return json.load(f)


def normalize(text):
    text = text.lower()
    text = re.sub(r"\s+for scenario \d+\.", ".", text)
    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


# Load final V5 training dataset
train = load_data(
    "nfr_category_train_optimized_v5.json"
)

# Do not load old augmentation again

validation = load_data(
    "nfr_category_validation.json"
)

reviewed_validation = load_data(
    "nfr_category_validation_reviewed_v2.json"
)

test = load_data(
    "nfr_category_test.json"
)

train_texts = {
    normalize(record["text"])
    for record in train
}

print("\n========== V5 DATA LEAKAGE CHECK ==========")

print("\nTotal training records:", len(train))
print("Separate augmentation records added: 0")

# Detect normalized duplicates
counts = Counter(
    normalize(record["text"])
    for record in train
)

duplicates = sum(
    count - 1
    for count in counts.values()
    if count > 1
)

print("\nNormalized training duplicates:", duplicates)


def check_overlap(name, records):
    matches = [
        record
        for record in records
        if normalize(record["text"]) in train_texts
    ]

    print(f"{name} overlap: {len(matches)}")

    return len(matches)


print("\n========== DATASET OVERLAP ==========")

original_overlap = check_overlap(
    "Original validation", validation
)

reviewed_overlap = check_overlap(
    "Reviewed validation", reviewed_validation
)

test_overlap = check_overlap(
    "Final test", test
)

print("\n========== CLASS DISTRIBUTION ==========")

label_counts = Counter(
    record["label"] for record in train
)

for label, count in sorted(label_counts.items()):
    print(f"{label}: {count}")

print("\nTotal quality attributes:", len(label_counts))

print("\n========== FINAL VERIFICATION ==========")

if (
    duplicates == 0
    and original_overlap == 0
    and reviewed_overlap == 0
    and test_overlap == 0
    and len(label_counts) == 11
    and len(train) == 1018
):
    print("PASSED: V5 normalized data checks successful.")
else:
    print("REVIEW REQUIRED: Dataset issues detected.")

print("\n========== CHECK COMPLETED ==========")