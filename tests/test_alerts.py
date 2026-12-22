import pytest

from src.alerts import AlertCollector, has_data_issue, has_fever, is_high_risk


def patient(pid="DEMO001", bp="120/80", temp=98.6, age=45):
    return {"patient_id": pid, "blood_pressure": bp, "temperature": temp, "age": age}


def test_score_of_four_is_high_risk():
    assert is_high_risk(patient(bp="130/85", age=73))


def test_score_of_three_is_not_high_risk():
    assert not is_high_risk(patient(bp="140/90", age=30))


@pytest.mark.parametrize("temp, expected", [
    (99.6, True),
    (99.5, False),
    ("100.1", True),
    ("TEMP_ERROR", False),
    (None, False),
])
def test_fever(temp, expected):
    assert has_fever(patient(temp=temp)) == expected


@pytest.mark.parametrize("field, value", [
    ("blood_pressure", "150/"),
    ("blood_pressure", "/90"),
    ("blood_pressure", None),
    ("temperature", "TEMP_ERROR"),
    ("age", "fifty-three"),
    ("age", None),
])
def test_bad_field_is_a_data_issue(field, value):
    p = patient()
    p[field] = value
    assert has_data_issue(p)


def test_missing_field_is_a_data_issue():
    p = patient()
    del p["age"]
    assert has_data_issue(p)


def test_clean_patient_has_no_data_issue():
    assert not has_data_issue(patient())


def test_one_patient_can_be_in_several_lists():
    alerts = AlertCollector()
    alerts.add(patient("DEMO007", bp="150/95", temp="TEMP_ERROR", age=70))
    alerts.add(patient("DEMO008", bp="125/82", temp=102.3, age=59))

    assert alerts.result() == {
        "high_risk_patients": ["DEMO007", "DEMO008"],
        "fever_patients": ["DEMO008"],
        "data_quality_issues": ["DEMO007"],
    }


def test_duplicates_are_counted_once():
    alerts = AlertCollector()
    alerts.add_many([patient("DEMO005", temp=101.8), patient("DEMO005", temp=101.8)])
    assert alerts.result()["fever_patients"] == ["DEMO005"]


def test_records_without_an_id_are_skipped():
    alerts = AlertCollector()
    alerts.add({"blood_pressure": "180/110", "temperature": 103, "age": 80})
    alerts.add("not a patient")

    assert alerts.skipped == 2
    assert alerts.result() == {
        "high_risk_patients": [],
        "fever_patients": [],
        "data_quality_issues": [],
    }