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

    def test_disagreeing_sources_use_the_smaller(self):
        s = service(fig("cumulative_visitors", 35_000, "2026-11-18"), fig("cumulative_visitors", 15_000, "2026-11-09"))
        self.assertEqual(core.headline(s)["value"], 15_000)

    def test_later_growth_is_not_a_disagreement(self):
        s = service(fig("cumulative_visitors", 50_000, "2026-05"), fig("cumulative_visitors", 125_000, "2026-06"))
        self.assertEqual(core.headline(s)["value"], 125_000)

    def test_people_lead_within_the_same_size_group(self):
        s = service(fig("plays", 30_000_000), fig("cumulative_visitors", 2_200_000))
        self.assertEqual(core.headline(s)["metric"], "cumulative_visitors")
        s = service(fig("downloads", 100_000), fig("daily_peak", 8_000))
        self.assertEqual(core.headline(s)["metric"], "downloads")

    def test_people_ignores_plays_and_second_hand_counts(self):
        s = service(fig("plays", 9_000_000), fig("cumulative_users", 500_000, trust="retold"), fig("daily_peak", 8_000))
        self.assertEqual(core.people(s), 8_000)
        self.assertEqual(core.people(service(fig("downloads", 9))), 0)

    def test_views_and_money_never_set_the_tier(self):
        self.assertIsNone(core.tier(service(fig("pageviews", 5_000_000), fig("revenue_krw", 9e9))))

    def test_retold_loses_to_any_better_source(self):
        s = service(fig("cumulative_users", 900_000, trust="retold"), fig("downloads", 20_000))
        self.assertEqual(core.tier(s), 10_000)

    def test_board_ties_share_a_place(self):
        a, b, c = (service(fig("members", v), id=i) for i, v in [("a", 5), ("b", 9), ("c", 9)])
        self.assertEqual([(p, s["id"]) for p, s, _ in core.board([a, b, c], ("members",))], [(1, "b"), (1, "c"), (3, "a")])

    def test_validator_stops_unsourced_and_future(self):
        broken = service({**fig("members", 5), "sourceUrl": ""}, fig("members", 5, "2027-01"), aiEvidence={})
        text = " ".join(core.problems([broken], TODAY))
        for expected in ("no source", "future", "AI-made"):
            self.assertIn(expected, text)
        self.assertEqual(core.problems([service(fig("members", 5))], TODAY), [])

    def test_a_week_does_not_hide_the_total(self):
        s = service(fig("cumulative_visitors", 130_000), {**fig("cumulative_visitors", 9_000), "label": "첫 주 방문자"})
        self.assertEqual(core.headline(s)["value"], 130_000)

    def test_a_new_install_bucket_counts_at_once(self):
        s = service(fig("play_installs_floor", 500, "2027-01-04", "store"), fig("play_installs_floor", 1_000, "2027-01-11", "store"))
        self.assertEqual(core.headline(s)["value"], 1_000)

    def test_revenue_board_uses_the_smaller_of_two_claims(self):
        rows = core.board([service(fig("revenue_krw", 9e9), fig("revenue_krw", 1e9))], ("revenue_krw",))
        self.assertEqual(rows[0][2]["value"], 1e9)

    def test_validator_catches_records_that_would_break_the_build(self):
        for broken in (dict(kind="site"), dict(addedAt=None), dict(launched="2026-02-30"), dict(launched="2027-03"), dict(closed="2025-13")):
            self.assertNotEqual(core.problems([service(**broken)], TODAY), [], broken)

    def test_store_links_must_be_on_the_store(self):
        for link in ("javascript:alert(1)", "https://apps.apple.com.evil.example/x", "file:///etc/passwd"):
            self.assertIn("ios link", " ".join(core.problems([service(stores={"ios": link})], TODAY)))
        self.assertEqual(core.problems([service(stores={"ios": "https://apps.apple.com/kr/app/id1"})], TODAY), [])


if __name__ == "__main__":
    unittest.main()
