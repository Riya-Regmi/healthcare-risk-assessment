import argparse
import json
from pathlib import Path

from src import config
from src.alerts import AlertCollector
from src.client import ApiError, PatientApiClient

RAW_DATA_FILE = Path("data") / "raw_patients.json"


def collect_alerts(client):
    alerts = AlertCollector()
    all_patients = []
    for page, patients in client.iter_pages():
        alerts.add_many(patients)
        all_patients.extend(patients)
        print(f"page {page}: {len(patients)} patients processed")
    return alerts, all_patients


def save_raw(patients):
    RAW_DATA_FILE.parent.mkdir(exist_ok=True)
    RAW_DATA_FILE.write_text(json.dumps(patients, indent=2), encoding="utf-8")
    print(f"Saved raw data to {RAW_DATA_FILE}")


def print_summary(alerts, patients):
    ids = [p.get("patient_id") for p in patients if isinstance(p, dict)]
    print(f"\nRecords received: {len(patients)}   Unique patients: {len(set(ids))}")
    if alerts.skipped:
        print(f"WARNING: {alerts.skipped} record(s) had no patient_id and were skipped")
    for name, values in alerts.result().items():
        print(f"\n{name} ({len(values)}):\n  {values}")


def check_count(patients, reported_total):
    received = len({p.get("patient_id") for p in patients if isinstance(p, dict) and p.get("patient_id")})
    if reported_total is None:
        print("\nNote: the API didn't report a total, so the patient count wasn't checked")
        return True
    if received < reported_total:
        print(f"\nWARNING: the API reported {reported_total} patients but only {received} were received")
        return False
    print(f"\nCount check: received {received} patients, API reported {reported_total}")
    return True


def main():
    parser = argparse.ArgumentParser(description="Patient risk alerts")
    parser.add_argument("--submit", action="store_true",
                        help="send the results (uses 1 of your 3 attempts)")
    args = parser.parse_args()

    client = PatientApiClient(config.get_api_key())

    try:
        alerts, patients = collect_alerts(client)
    except ApiError as error:
        print(f"\nFAILED to download all patients: {error}")
        print("Nothing was submitted.")
        raise SystemExit(1)

    save_raw(patients)
    print_summary(alerts, patients)
    complete = check_count(patients, client.reported_total)

    if not args.submit:
        print("\nDry run: nothing was sent. Add --submit to send (uses 1 of 3 attempts).")
        return

    if not complete:
        print("Not submitting because some patients are missing. Run it again.")
        raise SystemExit(1)

    if input("\nType YES to submit (uses 1 of 3 attempts): ").strip() != "YES":
        print("Cancelled. Nothing was sent.")
        return

    response = client.submit(alerts.result())
    print(json.dumps(response, indent=2))


if __name__ == "__main__":
    main()