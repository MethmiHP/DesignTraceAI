import json
from pathlib import Path

import torch

from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification
)

from sklearn.metrics import (
    accuracy_score,
    precision_recall_fscore_support,
    classification_report,
    confusion_matrix
)


BACKEND_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = (
    BACKEND_DIR
    / "training"
    / "requirement_analysis"
    / "prepared_data"
)

MODEL_DIR = (
    BACKEND_DIR
    / "trained_models"
    / "requirement_analysis"
    / "nfr_category"
    / "roberta_optimized_v5_a"
    / "final"
)

VALIDATION_FILE = (
    DATA_DIR
    / "nfr_category_validation_reviewed_v2.json"
)

OUTPUT_FILE = (
    DATA_DIR
    / "E32_NFR_V5_A_Reviewed_Validation_Results.json"
)


print("\n========== V5-A REVIEWED VALIDATION EVALUATION ==========")

# Load validation data

with open(VALIDATION_FILE, encoding="utf-8") as f:
    records = json.load(f)

print("Validation records:", len(records))

assert len(records) == 79, "Unexpected validation size"


# Load trained V5-A model

print("\nLoading V5-A tokenizer and model...")

tokenizer = AutoTokenizer.from_pretrained(
    MODEL_DIR
)

model = AutoModelForSequenceClassification.from_pretrained(
    MODEL_DIR
)

device = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

model.to(device)
model.eval()

print("Device:", device)


# Extract model labels

id2label = model.config.id2label

labels = [
    id2label[i]
    for i in sorted(id2label)
]

assert len(labels) == 11, "Unexpected number of quality attributes"

assert all(
    record["label"] in labels
    for record in records
), "Unknown validation label"

true_labels = []
predicted_labels = []
predictions = []


# Generate predictions

print("\nEvaluating requirements...")

with torch.no_grad():

    for i, record in enumerate(records):

        text = record["text"]
        true_label = record["label"]

        inputs = tokenizer(
            text,
            return_tensors="pt",
            truncation=True,
            max_length=512
        )

        inputs = {
            key: value.to(device)
            for key, value in inputs.items()
        }

        outputs = model(**inputs)

        probabilities = torch.softmax(
            outputs.logits,
            dim=-1
        )

        predicted_id = int(
            probabilities.argmax(dim=-1).item()
        )

        predicted_label = id2label[predicted_id]

        confidence = float(
            probabilities[0, predicted_id].item()
        )

        true_label_id = model.config.label2id[true_label]

        true_label_probability = float(
            probabilities[0, true_label_id].item()
        )

        true_labels.append(true_label)
        predicted_labels.append(predicted_label)

        predictions.append({
            "record_id": i + 1,
            "text": text,
            "true_label": true_label,
            "predicted_label": predicted_label,
            "confidence": confidence,
            "true_label_probability": true_label_probability,
            "correct": true_label == predicted_label
        })


# Calculate evaluation metrics

accuracy = accuracy_score(
    true_labels,
    predicted_labels
)

macro_precision, macro_recall, macro_f1, _ = (
    precision_recall_fscore_support(
        true_labels,
        predicted_labels,
        labels=labels,
        average="macro",
        zero_division=0
    )
)

weighted_precision, weighted_recall, weighted_f1, _ = (
    precision_recall_fscore_support(
        true_labels,
        predicted_labels,
        labels=labels,
        average="weighted",
        zero_division=0
    )
)

correct_count = sum(
    item["correct"]
    for item in predictions
)

incorrect_predictions = [
    item
    for item in predictions
    if not item["correct"]
]


# Display evaluation results

print("\n========== V5-A REVIEWED VALIDATION RESULTS ==========")

print(f"Total records: {len(records)}")
print(f"Correct predictions: {correct_count}")
print(f"Incorrect predictions: {len(incorrect_predictions)}")

print(f"\nAccuracy: {accuracy * 100:.2f}%")

print(f"Macro Precision: {macro_precision * 100:.2f}%")
print(f"Macro Recall: {macro_recall * 100:.2f}%")
print(f"Macro F1: {macro_f1 * 100:.2f}%")

print(f"\nWeighted Precision: {weighted_precision * 100:.2f}%")
print(f"Weighted Recall: {weighted_recall * 100:.2f}%")
print(f"Weighted F1: {weighted_f1 * 100:.2f}%")


# Classification report

print("\n========== CLASSIFICATION REPORT ==========")

print(
    classification_report(
        true_labels,
        predicted_labels,
        labels=labels,
        zero_division=0,
        digits=4
    )
)


# Confusion matrix

matrix = confusion_matrix(
    true_labels,
    predicted_labels,
    labels=labels
)

print("\n========== CONFUSION MATRIX ==========")

print("Label order:", labels)

print(matrix)


# Incorrect prediction analysis

print("\n========== INCORRECT PREDICTIONS ==========")

if not incorrect_predictions:

    print("No incorrect predictions found.")

else:

    for item in incorrect_predictions:

        print(f"\nRecord ID: {item['record_id']}")

        print(f"Requirement: {item['text']}")

        print(f"Actual: {item['true_label']}")

        print(f"Predicted: {item['predicted_label']}")

        print(
            f"Prediction Confidence: "
            f"{item['confidence'] * 100:.2f}%"
        )

        print(
            f"Actual Label Probability: "
            f"{item['true_label_probability'] * 100:.2f}%"
        )

        print("-" * 70)


# Save evaluation results

results = {
    "model": "roberta_optimized_v5_a",
    "validation_dataset": VALIDATION_FILE.name,
    "total_records": len(records),
    "correct_predictions": correct_count,
    "incorrect_predictions": len(incorrect_predictions),
    "accuracy": accuracy,
    "macro_precision": macro_precision,
    "macro_recall": macro_recall,
    "macro_f1": macro_f1,
    "weighted_precision": weighted_precision,
    "weighted_recall": weighted_recall,
    "weighted_f1": weighted_f1,
    "labels": labels,
    "confusion_matrix": matrix.tolist(),
    "classification_report": classification_report(
        true_labels,
        predicted_labels,
        labels=labels,
        output_dict=True,
        zero_division=0
    ),
    "misclassified_records": incorrect_predictions,
    "predictions": predictions
}

with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        results,
        f,
        ensure_ascii=False,
        indent=2
    )

print("\nResults saved to:")

print(OUTPUT_FILE)

print("\nNo model weights were modified.")
print("No validation records were modified.")

print("\n========== EVALUATION COMPLETED ==========")