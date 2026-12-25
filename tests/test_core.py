"""Run: python -m unittest discover tests"""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import core

TODAY = date(2026, 12, 25)


def fig(metric, value, as_of="2026-06", trust="press"):
    return {"metric": metric, "value": value, "asOf": as_of, "trust": trust,
            "sourceName": "x", "sourceUrl": "https://example.com/a"}


def service(*figures, **extra):
    return {"id": "a", "name": "A", "oneLiner": "o", "story": "s", "category": "게임", "kind": "game", "addedAt": "2026-12-25", "url": None,
            "aiEvidence": {"level": "full", "url": "https://example.com"}, "figures": list(figures), **extra}


class Rules(unittest.TestCase):
    def test_korean_number_never_rounds(self):
        for n, text in [(18_529, "1만 8,529"), (2_460_000, "246만"), (125_000, "12만 5천"),
                        (9_999, "9,999"), (5_000_000_000, "50억"), (100_010_001, "1억 1만 1")]:
            self.assertEqual(core.korean_number(n), text)

    def test_english_number_never_rounds(self):
        for n, text in [(2_460_000, "2.46M"), (125_000, "125K"), (32_179, "32,179"), (9_000, "9,000"), (6_423_000, "6.423M"), (11_200, "11.2K"), (11_125, "11,125"), (386_302, "386,302"),
                        (1_332_409, "1,332,409"), (5_000_000_000, "5B")]:
            self.assertEqual(core.english_number(n), text)

    def test_validator_stops_unsourced_and_future(self):
        broken = service({**fig("members", 5), "sourceUrl": ""}, fig("members", 5, "2027-01"), aiEvidence={})
        text = " ".join(core.problems([broken], TODAY))
        for expected in ("no source", "future", "AI-made"):
            self.assertIn(expected, text)
        self.assertEqual(core.problems([service(fig("members", 5))], TODAY), [])

    def test_validator_catches_records_that_would_break_the_build(self):
        for broken in (dict(kind="site"), dict(addedAt=None), dict(launched="2026-02-30"), dict(launched="2027-03"), dict(closed="2025-13")):
            self.assertNotEqual(core.problems([service(**broken)], TODAY), [], broken)

    def test_store_links_must_be_on_the_store(self):
        for link in ("javascript:alert(1)", "https://apps.apple.com.evil.example/x", "file:///etc/passwd"):
            self.assertIn("ios link", " ".join(core.problems([service(stores={"ios": link})], TODAY)))
        self.assertEqual(core.problems([service(stores={"ios": "https://apps.apple.com/kr/app/id1"})], TODAY), [])


if __name__ == "__main__":
    unittest.main()
