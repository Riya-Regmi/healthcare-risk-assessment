import math


def parse_number(value):
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value.strip())
        except ValueError:
            return None
    else:
        return None
    if not math.isfinite(number):  # blocks "nan" and "inf"
        return None
    return number


def parse_blood_pressure(value):
    if not isinstance(value, str):
        return None
    parts = value.split("/")
    if len(parts) != 2:
        return None
    systolic = parse_number(parts[0])
    diastolic = parse_number(parts[1])
    if systolic is None or diastolic is None:
        return None
    return systolic, diastolic


def score_blood_pressure(value):
    reading = parse_blood_pressure(value)
    if reading is None:
        return 0
    systolic, diastolic = reading
    # Check the highest stage first, so "use the higher stage" happens automatically.
    if systolic >= 140 or diastolic >= 90:
        return 3  # Stage 2
    if systolic >= 130 or diastolic >= 80:
        return 2  # Stage 1
    if systolic >= 120:
        return 1  # Elevated (diastolic is already < 80 here)
    return 0  # Normal


def score_temperature(value):
    temp = parse_number(value)
    if temp is None:
        return 0
    if temp >= 101.0:
        return 2  # High fever
    if temp >= 99.6:
        return 1  # Low fever
    return 0  # Normal


def score_age(value):
    age = parse_number(value)
    if age is None:
        return 0
    if age > 65:
        return 2
    if age >= 40:
        return 1
    return 0


def total_risk(patient):
    return (
        score_blood_pressure(patient.get("blood_pressure"))
        + score_temperature(patient.get("temperature"))
        + score_age(patient.get("age"))
    )