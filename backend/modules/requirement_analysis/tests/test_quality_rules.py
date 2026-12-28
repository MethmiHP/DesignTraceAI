import pytest

from modules.requirement_analysis.rules import (
    detect_ambiguous_terms,
    detect_placeholders,
    detect_weak_quantifiers,
    run_quality_rules,
)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("The system shall respond fast.", "fast"),
        ("The interface shall be easy to use.", "easy"),
        ("The system shall be user-friendly.", "user-friendly"),
        ("The system shall respond QUICKLY.", "quickly"),
        ("The system shall provide high performance.", "high performance"),
    ]
)
def test_ambiguous_term_detection(text, expected):

    assert expected in detect_ambiguous_terms(text)


@pytest.mark.parametrize(
    "text",
    [
        "Someone shall approve the request.",
        "The system shall reject insecure connections.",
        "The FastAPI backend shall expose an endpoint.",
        "The system shall generate a summary.",
    ]
)
def test_partial_word_false_positives(text):

    assert detect_ambiguous_terms(text) == []


@pytest.mark.parametrize(
    "text, expected",
    [
        ("The maximum limit is TBD.", "tbd"),
        ("The delivery date is TBA.", "tba"),
        ("The response time is to be determined.", "to be determined"),
        ("The threshold is to be confirmed.", "to be confirmed"),
        ("The platform is to be decided.", "to be decided"),
    ]
)
def test_placeholder_detection(text, expected):

    assert expected in detect_placeholders(text)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("The system shall support many users.", "many"),
        ("The system shall support several devices.", "several"),
        ("The system shall often refresh data.", "often"),
        ("The application shall retain some records.", "some"),
    ]
)
def test_weak_quantifier_detection(text, expected):

    assert expected in detect_weak_quantifiers(text)


def test_ambiguous_requirement():

    result = run_quality_rules(
        "The system shall respond quickly."
    )

    assert result["ambiguous"] is True
    assert result["incomplete"] is False


def test_incomplete_requirement():

    result = run_quality_rules(
        "The maximum number of users is TBD."
    )

    assert result["incomplete"] is True


def test_clear_requirement():

    result = run_quality_rules(
        "The system shall respond within 2 seconds."
    )

    assert result["ambiguous"] is False
    assert result["incomplete"] is False


def test_multiple_quality_issues():

    result = run_quality_rules(
        "The system shall respond quickly within a limit that is TBD."
    )

    assert result["ambiguous"] is True
    assert result["incomplete"] is True


def test_empty_text():

    result = run_quality_rules("")

    assert result["ambiguous"] is False
    assert result["incomplete"] is False
    assert result["ambiguous_terms"] == []
    assert result["placeholders"] == []
    assert result["weak_quantifiers"] == []