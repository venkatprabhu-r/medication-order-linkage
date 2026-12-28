"""Count potential training examples. No model fitting or patient-level output.

Source: Johnson et al. (2023), MIMIC-IV Clinical Database Demo v2.2,
PhysioNet, https://doi.org/10.13026/dp1f-ex47 (Open Database License 1.0).
Download prescriptions.csv.gz and emar.csv.gz from the public hosp directory.
Run python check_feasibility.py --data-dir path/to/hosp
"""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
from statistics import median

HASHES = {
    "prescriptions.csv.gz": "33c392ba5b9299b08eca0a61911ba106f0aebdba26ed31b856bb9ffd49fe3654",
    "emar.csv.gz": "f14a4b5597abcc2e8d62d291c7839347ef6260d4c548ea534ab62df6b2f49adc",
}


def rows(folder, filename):
    source = folder / filename
    if hashlib.sha256(source.read_bytes()).hexdigest() != HASHES[filename]:
        raise ValueError("Expected unmodified MIMIC-IV Demo v2.2 file " + filename)
    with gzip.open(source, "rt", encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def normalize(value):
    return " ".join(re.findall("[a-z0-9]+", value.lower()))


def audit(folder):
    counts = Counter()
    groups = defaultdict(set)
    by_name = defaultdict(set)
    by_poe = defaultdict(set)
    for row in rows(folder, "prescriptions.csv.gz"):
        counts["prescription_rows"] += 1
        stay = row["subject_id"], row["hadm_id"]
        key = row["pharmacy_id"]
        if not all(stay) or not key:
            continue
        groups[stay].add(key)
        name = normalize(row["drug"])
        if name:
            by_name[stay, name].add(key)
        if row["poe_id"]:
            by_poe[stay, row["poe_id"]].add(key)

    distinct, stays, linked, sizes = set(), set(), set(), []
    patients = Counter()
    for event in rows(folder, "emar.csv.gz"):
        eid = event["emar_id"]
        if not eid or eid in distinct:
            raise ValueError("Expected unique, nonempty event IDs")
        distinct.add(eid)
        stay = event["subject_id"], event["hadm_id"]
        truth = event["pharmacy_id"]
        if not all(stay) or not truth:
            counts["incomplete_key"] += 1
            continue
        if truth not in groups.get(stay, set()):
            counts["complete_but_unlinked"] += 1
            continue
        sizes.append(len(groups[stay]))
        patients[stay[0]] += 1
        stays.add(stay)
        linked.add((stay, truth))
        if not event["charttime"]:
            counts["missing_chart_time"] += 1
        if len(by_poe.get((stay, event["poe_id"]), ())) == 1:
            counts["unique_alternate_order_id"] += 1
            counts["correct_unique_alternate_order_id"] += int(truth in by_poe[stay, event["poe_id"]])
        name = normalize(event["medication"])
        if not name:
            counts["no_normalized_event_name"] += 1
        hits = by_name.get((stay, name), set())
        if not hits:
            counts["zero_name_matches"] += 1
        elif len(hits) > 1:
            counts["multiple_name_matches"] += 1
            counts["reference_in_multiple_matches"] += int(truth in hits)
        else:
            counts["unique_name_match"] += 1
            counts["correct_unique_name_match"] += int(truth in hits)

    n = len(sizes)
    assert len(distinct) == counts["incomplete_key"] + counts["complete_but_unlinked"] + n
    assert n == sum(counts[k] for k in ["zero_name_matches", "multiple_name_matches", "unique_name_match"])
    assert n and patients
    return {
        "source": "MIMIC-IV Clinical Database Demo v2.2, doi:10.13026/dp1f-ex47",
        "scope": "Descriptive feasibility counts on all recoverable events. No fitted model.",
        "all_events": len(distinct),
        "recoverable_events": n,
        "recoverable_patients": len(patients),
        "recoverable_admissions": len(stays),
        "reference_order_groups": len(linked),
        "largest_patient_contribution": max(patients.values()),
        "candidate_count_min_median_max": [min(sizes), median(sizes), max(sizes)],
        "candidate_pairs": sum(sizes),
        "counts": dict(sorted(counts.items())),
        "unique_name_coverage": round(counts["unique_name_match"] / n, 6),
        "unique_name_precision": round(counts["correct_unique_name_match"] / counts["unique_name_match"], 6),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    print(json.dumps(audit(parser.parse_args().data_dir), indent=2))
