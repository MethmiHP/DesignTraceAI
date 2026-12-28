# Applies rule-based quality checks to requirement text by detecting ambiguous terms,
# placeholder expressions, and weak quantifiers that may indicate ambiguity or incompleteness
import re


AMBIGUOUS_TERMS = [
    "fast",
    "quick",
    "quickly",
    "easy",
    "easily",
    "user friendly",
    "user-friendly",
    "efficient",
    "efficiently",
    "secure",
    "high performance",
    "soon",
    "appropriate",
    "reasonable",
    "sufficient",
    "several",
    "many",
    "some",
    "normally",
    "usually",
    "etc",
]


PLACEHOLDER_TERMS = [
    "tbd",
    "tba",
    "to be decided",
    "to be determined",
    "to be confirmed",
]


WEAK_QUANTIFIERS = [
    "many",
    "some",
    "several",
    "few",
    "often",
    "usually",
]


def find_matching_terms(
    text: str,
    terms: list[str]
) -> list[str]:

    found = []

    for term in terms:

        pattern = (
            r"\b"
            + re.escape(term)
            + r"\b"
        )

        if re.search(
            pattern,
            text,
            re.IGNORECASE
        ):
            found.append(term)

    return found


def detect_ambiguous_terms(text: str) -> list[str]:

    return find_matching_terms(
        text,
        AMBIGUOUS_TERMS
    )


def detect_placeholders(text: str) -> list[str]:

    return find_matching_terms(
        text,
        PLACEHOLDER_TERMS
    )


def detect_weak_quantifiers(text: str) -> list[str]:

    return find_matching_terms(
        text,
        WEAK_QUANTIFIERS
    )


def run_quality_rules(text: str) -> dict:

    ambiguous_terms = detect_ambiguous_terms(text)

    placeholders = detect_placeholders(text)

    weak_quantifiers = detect_weak_quantifiers(text)

    ambiguous = bool(
        ambiguous_terms
        or weak_quantifiers
    )

    incomplete = bool(placeholders)

    return {
        "ambiguous": ambiguous,
        "incomplete": incomplete,
        "ambiguous_terms": ambiguous_terms,
        "placeholders": placeholders,
        "weak_quantifiers": weak_quantifiers,
    }