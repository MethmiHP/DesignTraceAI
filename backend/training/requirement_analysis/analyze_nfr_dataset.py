import json
from collections import Counter, defaultdict
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

DATA_FILE = (
    BASE_DIR
    / "prepared_data"
    / "nfr_category_train_v2.json"
)


NFR_LABELS = [
    "Availability",
    "Fault Tolerance",
    "Legal",
    "Look and Feel",
    "Maintainability",
    "Operational",
    "Performance",
    "Portability",
    "Scalability",
    "Security",
    "Usability",
]


def normalize_text(text: str) -> str:
    return " ".join(
        text.lower().strip().split()
    )


def main():

    with open(
        DATA_FILE,
        "r",
        encoding="utf-8",
    ) as file:
        records = json.load(file)

    print("\n===================================")
    print("NFR DATASET ANALYSIS")
    print("===================================")

    print(
        "\nTotal records:",
        len(records),
    )

    # -----------------------------------------
    # Class distribution
    # -----------------------------------------
    label_counts = Counter(
        item["label"]
        for item in records
    )

    print(
        "\nCLASS DISTRIBUTION"
    )

    print(
        "-----------------------------------"
    )

    for label in NFR_LABELS:

        count = label_counts.get(
            label,
            0,
        )

        needed = max(
            0,
            150 - count,
        )

        print(
            f"{label:18}"
            f" current={count:3}"
            f" need={needed:3}"
        )

    # -----------------------------------------
    # Exact duplicate detection
    # -----------------------------------------
    text_map = defaultdict(list)

    for index, item in enumerate(records):

        normalized = normalize_text(
            item["text"]
        )

        text_map[normalized].append(
            (
                index,
                item["label"],
            )
        )

    duplicate_groups = {
        text: values
        for text, values
        in text_map.items()
        if len(values) > 1
    }

    print(
        "\nEXACT DUPLICATES"
    )

    print(
        "-----------------------------------"
    )

    if not duplicate_groups:

        print(
            "No exact duplicates found."
        )

    else:

        for text, entries in (
            duplicate_groups.items()
        ):

            print(
                "\nText:",
                text,
            )

            for index, label in entries:

                print(
                    f"  index={index}"
                    f" label={label}"
                )

    # -----------------------------------------
    # Conflicting duplicate labels
    # -----------------------------------------
    print(
        "\nCONFLICTING LABELS"
    )

    print(
        "-----------------------------------"
    )

    conflict_count = 0

    for text, entries in (
        duplicate_groups.items()
    ):

        labels = {
            label
            for _, label in entries
        }

        if len(labels) > 1:

            conflict_count += 1

            print(
                "\nText:",
                text,
            )

            print(
                "Labels:",
                labels,
            )

    if conflict_count == 0:

        print(
            "No duplicate text with "
            "conflicting labels found."
        )

    # -----------------------------------------
    # Very short requirements
    # -----------------------------------------
    print(
        "\nVERY SHORT REQUIREMENTS"
    )

    print(
        "-----------------------------------"
    )

    short_count = 0

    for index, item in enumerate(records):

        word_count = len(
            item["text"].split()
        )

        if word_count < 5:

            short_count += 1

            print(
                f"{index}: "
                f"[{item['label']}] "
                f"{item['text']}"
            )

    if short_count == 0:

        print(
            "No very short requirements found."
        )

    # -----------------------------------------
    # Unknown labels
    # -----------------------------------------
    print(
        "\nUNKNOWN LABELS"
    )

    print(
        "-----------------------------------"
    )

    unknown_labels = {
        item["label"]
        for item in records
        if item["label"]
        not in NFR_LABELS
    }

    if unknown_labels:

        print(
            unknown_labels
        )

    else:

        print(
            "No unknown labels found."
        )

    print(
        "\n==================================="
    )

    print(
        "ANALYSIS COMPLETE"
    )

    print(
        "===================================\n"
    )


if __name__ == "__main__":
    main()