"""Offline tests using invented orders and administration records only."""

from pathlib import Path
import unittest
from unittest.mock import patch

import check_feasibility as linkage


def order(key, name, patient="A", admission="one"):
    return dict(subject_id=patient, hadm_id=admission, pharmacy_id=key,
                drug=name, poe_id="ref-" + key)


def event(uid, key, name, patient="A", admission="one"):
    return dict(subject_id=patient, hadm_id=admission, pharmacy_id=key,
                emar_id=uid, medication=name, poe_id="ref-" + key, charttime="t")


def audit(orders, events):
    files = {"prescriptions.csv.gz": orders, "emar.csv.gz": events}
    with patch("check_feasibility.rows", side_effect=lambda _, name: iter(files[name])):
        return linkage.audit(Path("."))


class LinkageTests(unittest.TestCase):
    def test_matching_and_denominators(self):
        orders = [order("x", "Alpha-1"), order("x", "Alpha-1"),
                  order("y", "Beta"), order("z", "Beta")]
        events = [
            event("a", "x", "ALPHA 1"),  # Unique after normalisation and deduplication
            event("b", "y", "Alpha-1"),  # Unique, but wrong order
            event("c", "z", "Beta"),     # Ambiguous, includes the reference
            event("d", "y", "Gamma"),
            event("e", "x", ""),
            event("f", "", "Beta"),       # Missing key
            event("g", "unknown", "Beta"),
        ]
        result = audit(orders, events)
        counts = result["counts"]
        self.assertEqual(result["all_events"], 7)
        self.assertEqual(result["recoverable_events"], 5)
        self.assertEqual(counts["incomplete_key"], 1)
        self.assertEqual(counts["complete_but_unlinked"], 1)
        self.assertEqual(counts["prescription_rows"], 4)
        self.assertEqual(result["candidate_pairs"], 5 * 3)
        self.assertEqual(counts["unique_name_match"], 2)
        self.assertEqual(counts["correct_unique_name_match"], 1)
        self.assertEqual(counts["multiple_name_matches"], 1)
        self.assertEqual(counts["reference_in_multiple_matches"], 1)
        self.assertEqual(counts["no_normalized_event_name"], 1)
        self.assertEqual(counts["zero_name_matches"], 2)
        self.assertEqual(result["unique_name_coverage"], 2 / 5)
        self.assertEqual(result["unique_name_precision"], 1 / 2)

    def test_orders_do_not_cross_patient_or_admission_boundaries(self):
        orders = [order("x", "Alpha"), order("y", "Alpha", patient="B"),
                  order("z", "Alpha", admission="two")]
        events = [event("a", "x", "Alpha"), event("b", "y", "Alpha"),
                  event("c", "z", "Alpha")]
        result = audit(orders, events)
        self.assertEqual(result["counts"]["complete_but_unlinked"], 2)
        self.assertEqual(result["counts"]["correct_unique_name_match"], 1)
        self.assertEqual(result["candidate_pairs"], 1)

    def test_duplicate_or_missing_event_id(self):
        for uid in ("a", ""):
            with self.subTest(uid=uid), self.assertRaisesRegex(ValueError, "event IDs"):
                audit([order("x", "Alpha")],
                      [event("a", "x", "Alpha"), event(uid, "x", "Alpha")])

    def test_checksum_checked_before_parsing(self):
        with patch.object(Path, "read_bytes", return_value=b"fictional input"):
            with self.assertRaisesRegex(ValueError, "Expected unmodified"):
                list(linkage.rows(Path("."), "prescriptions.csv.gz"))


if __name__ == "__main__":
    unittest.main()
