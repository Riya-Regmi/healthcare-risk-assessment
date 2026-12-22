import pytest

from src.scoring import score_age, score_blood_pressure, score_temperature, total_risk


@pytest.mark.parametrize("bp, expected", [
    ("119/79", 0),
    ("120/79", 1),
    ("129/79", 1),
    ("130/79", 2),
    ("119/80", 2),
    ("139/89", 2),
    ("140/70", 3),
    ("110/90", 3),
    ("120/80", 2),
    ("125/82", 2),
    ("128/92", 3),
])
def test_blood_pressure_stages(bp, expected):
    assert score_blood_pressure(bp) == expected


@pytest.mark.parametrize("bp", [
    "150/", "/90", "INVALID_BP_FORMAT", "N/A", "", None, "abc/def", "120/80/70", 12080,
])
def test_invalid_blood_pressure_scores_zero(bp):
    assert score_blood_pressure(bp) == 0


@pytest.mark.parametrize("temp, expected", [
    (98.6, 0),
    (99.5, 0),
    (99.6, 1),
    (100.9, 1),
    (101.0, 2),
    ("101.5", 2),
])
def test_temperature(temp, expected):
    assert score_temperature(temp) == expected


@pytest.mark.parametrize("temp", ["TEMP_ERROR", "invalid", None, "", "nan"])
def test_invalid_temperature_scores_zero(temp):
    assert score_temperature(temp) == 0


@pytest.mark.parametrize("age, expected", [
    (39, 0),
    (40, 1),
    (65, 1),
    (66, 2),
    ("45", 1),
])
def test_age(age, expected):
    assert score_age(age) == expected


@pytest.mark.parametrize("age", [None, "", "fifty-three", "unknown", True])
def test_invalid_age_scores_zero(age):
    assert score_age(age) == 0


def test_total_risk_adds_all_three():
    assert total_risk({"blood_pressure": "125/82", "temperature": 102.3, "age": 59}) == 5


def test_total_risk_counts_bad_age_as_zero():
    assert total_risk({"blood_pressure": "145/90", "temperature": 98.6, "age": None}) == 3