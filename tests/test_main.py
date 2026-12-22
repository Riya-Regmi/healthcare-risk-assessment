from src.main import check_count


def patients(*ids):
    return [{"patient_id": pid} for pid in ids]


def test_all_patients_received():
    assert check_count(patients("A", "B", "C"), 3)


def test_missing_patient_is_caught():
    assert not check_count(patients("A", "B"), 3)


def test_duplicates_do_not_hide_a_missing_patient():
    assert not check_count(patients("A", "A", "B"), 3)


def test_no_total_from_api_does_not_block():
    assert check_count(patients("A"), None)
