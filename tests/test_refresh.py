import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import refresh


class Store(unittest.TestCase):
    def test_reads_korean_install_buckets(self):
        for text, value in [("10만+", 100_000), ("500+", 500), ("1,000만+", 10_000_000), ("1천+", 1_000)]:
            self.assertEqual(refresh.installs(f'<div class="a">{text}</div><div class="b">다운로드 횟수</div>'), value)
        self.assertIsNone(refresh.installs("<div>4.5</div>"))

    def test_same_value_moves_the_date_and_new_value_adds_a_row(self):
        s = {"figures": []}
        self.assertTrue(refresh.record(s, "ios_ratings", 5, "App Store", "u", "2026-12-25"))
        self.assertFalse(refresh.record(s, "ios_ratings", 5, "App Store", "u", "2027-01-01"))
        self.assertTrue(refresh.record(s, "ios_ratings", 9, "App Store", "u", "2027-01-08"))
        self.assertEqual([(f["value"], f["asOf"]) for f in s["figures"]], [(5, "2027-01-01"), (9, "2027-01-08")])


if __name__ == "__main__":
    unittest.main()
