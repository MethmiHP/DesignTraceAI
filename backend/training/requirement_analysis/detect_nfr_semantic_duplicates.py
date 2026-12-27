
import json
import csv
from pathlib import Path
from collections import Counter
from sentence_transformers import SentenceTransformer, util

# Dataset paths
DATA_DIR = Path(__file__).resolve().parent / "prepared_data"

INPUT_FILE = (
    DATA_DIR / "nfr_category_train_reviewed_v5_candidate.json"
)

OUTPUT_FILE = (
    DATA_DIR / "nfr_category_v5_semantic_similarity_audit_080.csv"
)

SIMILARITY_THRESHOLD = 0.80

# Load dataset
with open(INPUT_FILE, encoding="utf-8") as f:
    records = json.load(f)

texts = [record["text"] for record in records]
labels = [record["label"] for record in records]

print("\n========== V5 SEMANTIC DUPLICATE ANALYSIS ==========")
print("Total requirements:", len(records))

# Load sentence embedding model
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

# Calculate cosine similarity
similarity_matrix = util.cos_sim(
    embeddings,
    embeddings
).cpu().numpy()

candidates = []
same_label_count = 0
different_label_count = 0

for i in range(len(records)):
    for j in range(i + 1, len(records)):

        score = float(similarity_matrix[i][j])

        if score >= SIMILARITY_THRESHOLD:

            same_label = labels[i] == labels[j]

            if same_label:
                same_label_count += 1
                issue = "Potential semantic duplicate"
            else:
                different_label_count += 1
                issue = "Potential label inconsistency"

            candidates.append({
                "record_1": i + 1,
                "record_2": j + 1,
                "requirement_1": texts[i],
                "requirement_2": texts[j],
                "label_1": labels[i],
                "label_2": labels[j],
                "similarity": round(score, 4),
                "issue": issue,
                "decision": "Review"
            })

# Sort by similarity
candidates.sort(
    key=lambda x: x["similarity"],
    reverse=True
)

# Export audit CSV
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
    writer.writerows(candidates)

print("\n========== SIMILARITY RESULTS ==========")

print("Similarity threshold:", SIMILARITY_THRESHOLD)
print("Total candidate pairs:", len(candidates))
print("Same-label similar pairs:", same_label_count)
print("Different-label similar pairs:", different_label_count)

print("\n========== CANDIDATES BY CATEGORY ==========")

category_counts = Counter(
    candidate["label_1"]
    for candidate in candidates
    if candidate["label_1"] == candidate["label_2"]
)

for label, count in sorted(category_counts.items()):
    print(f"{label}: {count}")

print("\nAudit file saved to:")
print(OUTPUT_FILE)

print("\nNo training records were modified or removed.")
print("\n========== ANALYSIS COMPLETED ==========")
