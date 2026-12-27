import json
from pathlib import Path

import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from sklearn.metrics import classification_report, confusion_matrix

BASE_DIR = Path(__file__).resolve().parents[2]

MODEL_DIR = (
    BASE_DIR
    / "trained_models"
    / "requirement_analysis"
    / "nfr_category"
    / "roberta_optimized_v4"
    / "final"
)

DATA_FILE = (
    BASE_DIR
    / "training"
    / "requirement_analysis"
    / "prepared_data"
    / "nfr_category_validation_reviewed_v2.json"
)

# Load validation dataset
with open(DATA_FILE, encoding="utf-8") as f:
    records = json.load(f)

# Load trained model and tokenizer
tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR)

model = AutoModelForSequenceClassification.from_pretrained(
    MODEL_DIR
)

model.eval()

true_labels = []
predicted_labels = []

for record in records:

    inputs = tokenizer(
        record["text"],
        return_tensors="pt",
        truncation=True,
        max_length=512
    )

    with torch.no_grad():
        outputs = model(**inputs)

    prediction = outputs.logits.argmax(dim=1).item()

    predicted_label = model.config.id2label[prediction]

    true_labels.append(record["label"])
    predicted_labels.append(predicted_label)

labels = [
    model.config.id2label[i]
    for i in range(model.config.num_labels)
]

print("\nOPTIMIZED-V4 REVIEWED VALIDATION CLASSIFICATION REPORT\n")

print(
    classification_report(
        true_labels,
        predicted_labels,
        labels=labels,
        digits=4,
        zero_division=0
    )
)

print("\nCONFUSION MATRIX\n")

print("Label order:", labels)

print(
    confusion_matrix(
        true_labels,
        predicted_labels,
        labels=labels
    )
)

print("\nINCORRECT PREDICTIONS\n")

for record, actual, predicted in zip(
    records, true_labels, predicted_labels
):
    if actual != predicted:
        print(f"Requirement: {record['text']}")
        print(f"Actual: {actual}")
        print(f"Predicted: {predicted}")
        print("-" * 70)