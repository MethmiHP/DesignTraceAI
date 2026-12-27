import csv
import json
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = (
    BASE_DIR
    / "prepared_data"
    / "nfr_category_train_v2.json"
)

OUTPUT_FILE = (
    BASE_DIR
    / "prepared_data"
    / "nfr_category_review.csv"
)


def main():

    with open(
        INPUT_FILE,
        "r",
        encoding="utf-8",
    ) as file:
        records = json.load(file)

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as file:

        writer = csv.writer(file)

        writer.writerow(
            [
                "index",
                "text",
                "current_label",
                "review_label",
                "keep",
                "notes",
            ]
        )

        for index, record in enumerate(records):

            writer.writerow(
                [
                    index,
                    record["text"],
                    record["label"],
                    record["label"],
                    "YES",
                    "",
                ]
            )

    print(
        f"\nExported {len(records)} records."
    )

    print(
        "Review file:"
    )

    print(
        OUTPUT_FILE
    )


if __name__ == "__main__":
    main()