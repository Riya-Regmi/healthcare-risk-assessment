from src.scoring import parse_blood_pressure, parse_number, total_risk

HIGH_RISK_THRESHOLD = 4
FEVER_THRESHOLD = 99.6


def is_high_risk(patient):
    return total_risk(patient) >= HIGH_RISK_THRESHOLD


def has_fever(patient):
    temp = parse_number(patient.get("temperature"))
    return temp is not None and temp >= FEVER_THRESHOLD


def has_data_issue(patient):
    return (
        parse_blood_pressure(patient.get("blood_pressure")) is None
        or parse_number(patient.get("temperature")) is None
        or parse_number(patient.get("age")) is None
    )


class AlertCollector:
    def __init__(self):
        # Sets, so the same patient is never counted twice.
        self.high_risk = set()
        self.fever = set()
        self.data_issues = set()
        self.skipped = 0  # records with no patient_id (can't report them)

    def add(self, patient):
        if not isinstance(patient, dict) or not patient.get("patient_id"):
            self.skipped += 1
            return

        patient_id = patient["patient_id"]
        if is_high_risk(patient):
            self.high_risk.add(patient_id)
        if has_fever(patient):
            self.fever.add(patient_id)
        if has_data_issue(patient):
            self.data_issues.add(patient_id)

    def add_many(self, patients):
        for patient in patients:
            self.add(patient)

    def result(self):
        """The final answer, in the exact shape the submit API wants."""
        return {
            "high_risk_patients": sorted(self.high_risk),
            "fever_patients": sorted(self.fever),
            "data_quality_issues": sorted(self.data_issues),
        }