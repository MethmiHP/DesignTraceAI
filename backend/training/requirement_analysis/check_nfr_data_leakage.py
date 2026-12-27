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


train = load_data("nfr_category_train_optimized_v4.json")

augmentation = load_data("nfr_category_augmentation.json")

validation = load_data("nfr_category_validation.json")

reviewed_validation = load_data(
    "nfr_category_validation_reviewed_v2.json"
)

test = load_data("nfr_category_test.json")

combined_train = train + augmentation

train_texts = {
    normalize(record["text"])
    for record in combined_train
}

print("\n========== NFR DATA LEAKAGE CHECK ==========")

print("\nCleaned training records:", len(train))
print("Augmentation records:", len(augmentation))
print("Combined training records:", len(combined_train))

# Check duplicates within combined training data
counts = Counter(
    normalize(record["text"])
    for record in combined_train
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


print("\n========== DATASET OVERLAP ==========")

check_overlap("Original validation", validation)
check_overlap("Reviewed validation", reviewed_validation)
check_overlap("Final test", test)

print("\n========== CHECK COMPLETED ==========")