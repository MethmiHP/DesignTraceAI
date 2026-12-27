import json
import csv
from pathlib import Path

from sentence_transformers import SentenceTransformer, util


DATA_DIR = Path(__file__).resolve().parent / "prepared_data"

INPUT_FILE = (
    DATA_DIR
    / "nfr_category_validation_fresh_v5_candidate.json"
)

OUTPUT_FILE = (
    DATA_DIR
    / "E27_NFR_V5_Internal_Validation_Similarity.csv"
)

SIMILARITY_THRESHOLD = 0.80


# Load validation requirements

with open(INPUT_FILE, encoding="utf-8") as f:
    records = json.load(f)

texts = [
    record["text"].strip()
    for record in records
]

labels = [
    record["label"]
    for record in records
]


print("\n========== INTERNAL VALIDATION SCREENING ==========")

print("Total validation requirements:", len(records))

print("Similarity threshold:", SIMILARITY_THRESHOLD)


# Load sentence transformer

model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2"
)


# Generate embeddings

embeddings = model.encode(
    texts,
    convert_to_tensor=True,
    normalize_embeddings=True,
    show_progress_bar=True
)


# Calculate pairwise cosine similarity

similarity_matrix = util.cos_sim(
    embeddings,
    embeddings
).cpu().numpy()


results = []

same_label_count = 0

different_label_count = 0


for i in range(len(records)):

    for j in range(i + 1, len(records)):

        score = float(similarity_matrix[i][j])

        if score >= SIMILARITY_THRESHOLD:

            if labels[i] == labels[j]:

                issue = "Potential semantic duplicate"

                same_label_count += 1

            else:

                issue = "Potential label inconsistency"

                different_label_count += 1

            results.append({

                "record_1": i + 1,

                "record_2": j + 1,

                "requirement_1": texts[i],

                "requirement_2": texts[j],

                "label_1": labels[i],

                "label_2": labels[j],

                "similarity": round(score, 4),

                "issue": issue,

                "decision": "Pending review"

            })


results.sort(
    key=lambda x: x["similarity"],
    reverse=True
)


# Save audit CSV

fieldnames = [
    "record_1",
    "record_2",
    "requirement_1",
    "requirement_2",
    "label_1",
    "label_2",
    "similarity",
    "issue",
    "decision"
]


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

print("\n========== SCREENING RESULTS ==========")

print(
    "Total unique pairs compared:",
    len(records) * (len(records) - 1) // 2
)

print(
    "Potential duplicate pairs:",
    same_label_count
)

print(
    "Potential label inconsistencies:",
    different_label_count
)

print(
    "Total flagged pairs:",
    len(results)
)


print("\n========== AUDIT FILE ==========")

print(OUTPUT_FILE)

print("\nNo validation records were modified.")

print("\n========== SCREENING COMPLETED ==========")