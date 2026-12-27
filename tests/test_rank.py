from __future__ import annotations

import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import rank

T = date(2026, 12, 25)


def days(*pairs: tuple[int, int]) -> list[tuple[date, int]]:
    return [(T - timedelta(days=ago), v) for ago, v in pairs]


class Rank(unittest.TestCase):
    def test_tranco_climb_and_stale(self) -> None:
        p = rank.tranco(days((30, 300_000), (1, 100_000)), T)
        self.assertEqual((p.before, p.entered, p.climb), (300_000, False, 3))
        self.assertIsNone(rank.tranco(days((40, 5), (20, 5)), T))
        self.assertTrue(rank.tranco(days((10, 900_000), (1, 100_000)), T).entered)

    def test_gap_in_our_own_data_is_not_an_entry(self) -> None:
        one = rank.series({("2026-11-01", "_all", "crux_kr"): 9, ("2026-11-01", "a", "crux_kr"): 10_000})
        self.assertIsNone(rank.rising(rank.places("a", one, T)))
        two = rank.series({("2026-10-01", "_all", "crux_kr"): 9, ("2026-11-01", "_all", "crux_kr"): 9, ("2026-11-01", "a", "crux_kr"): 10_000})
        self.assertTrue(rank.rising(rank.places("a", two, T)).entered)

    def test_a_month_read_for_other_products_is_no_proof_of_entry(self) -> None:
        d = rank.series({("2026-10-01", "_all", "crux_kr"): 1, ("2026-11-01", "_all", "crux_kr"): 2, ("2026-11-01", "a", "crux_kr"): 10_000})
        self.assertIsNone(rank.rising(rank.places("a", d, T)))

    def test_old_lists_expire(self) -> None:
        d = rank.series({("2026-09-01", "_all", "crux_kr"): 9, ("2026-09-01", "a", "crux_kr"): 10_000})
        self.assertEqual(rank.places("a", d, T), {})

    def test_far_end_of_a_list_never_rises(self) -> None:
        d = rank.series({("2026-10-01", "_all", "crux_kr"): 9, ("2026-11-01", "_all", "crux_kr"): 9, ("2026-11-01", "a", "crux_kr"): 500_000})
        self.assertIsNone(rank.rising(rank.places("a", d, T)))
        slow = rank.series({((T - timedelta(days=n)).isoformat(), "a", "tranco"): v for n, v in ((30, 120), (1, 100))})
        self.assertIsNone(rank.rising(rank.places("a", slow, T)))

    def test_a_rise_in_korea_wins_over_a_bigger_one_elsewhere(self) -> None:
        kr, world = rank.Place("crux_kr", 50_000, 100_000), rank.Place("tranco", 100_000, 900_000)
        self.assertIs(rank.rising({"tranco": world, "crux_kr": kr}), kr)
        self.assertIs(rank.rising({"tranco": world, "crux_kr": rank.Place("crux_kr", 50_000, 50_000)}), world)

    def test_new_uses_the_earliest_release(self) -> None:
        self.assertFalse(rank.is_new({"launched": "2025-12"}, {"iosReleased": "2026-12-01"}, T))
        self.assertTrue(rank.is_new({"launched": "2026-11"}, {}, T))
        self.assertFalse(rank.is_new({"launched": None}, {}, T))

    def test_installs_gained_in_a_week(self) -> None:
        self.assertEqual(rank.gain(days((7, 1000), (0, 1500)), T), (500, 7))
        self.assertIsNone(rank.gain(days((3, 1000), (0, 1500)), T))
        self.assertIsNone(rank.gain(days((7, 1600), (0, 1500)), T))
        self.assertIsNone(rank.pace(5000, "2026-12-20", T))

    def test_one_world_rank_per_site(self) -> None:
        d = rank.series({("2026-11-01", "_all", "crux_global"): 9, ("2026-11-01", "a", "crux_global"): 50_000, ("2026-12-24", "a", "tranco"): 148_875})
        self.assertEqual(list(rank.places("a", d, T)), ["tranco"])

    def test_equal_readings_share_a_place(self) -> None:
        self.assertEqual([n for n, _ in rank.numbered([(5,), (5,), (9,)])], [1, 1, 3])


if __name__ == "__main__":
    unittest.main()
