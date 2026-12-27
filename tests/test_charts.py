from __future__ import annotations

import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import charts
import guard
import rank
import youtube

T = date(2027, 1, 10)


def at(ago: int) -> str:
    return (T - timedelta(days=ago)).isoformat()


class Past(unittest.TestCase):
    def data(self, history: charts.Places, now: list[str] | None = None) -> charts.Data:
        d = charts.Data.__new__(charts.Data)
        d.day, d.history = T, history
        d.services = [{"id": i, "addedAt": "2026-12-25"} for i in "abc"] + [{"id": "n", "addedAt": at(1)}]
        d.by_id = {s["id"]: s for s in d.services}
        d.series = {"play_installs": {}}
        d.charts = {"sites/world": [(n, (n, {"id": i})) for n, i in enumerate(now or [], 1)], "sites": []}
        return d

    def test_move_needs_a_week_and_a_level_chart(self) -> None:
        d = self.data({at(7): {"sites/world": {"a": 3, "b": 1}}}, ["a", "b"])
        self.assertEqual((d.move("sites/world", "a"), d.move("sites/world", "b")), (1, -1))
        self.assertIsNone(self.data({at(3): {"sites/world": {"a": 3}}}, ["a"]).move("sites/world", "a"))
        self.assertIsNone(d.move("sites", "a"))

    def test_a_new_listing_does_not_push_others_down(self) -> None:
        d = self.data({at(7): {"sites/world": {"a": 1, "b": 2}}}, ["n", "b", "a"])
        self.assertEqual((d.move("sites/world", "a"), d.move("sites/world", "b"), d.move("sites/world", "n")), (-1, 1, None))

    def test_listed_at_noon_is_not_an_entry_next_morning(self) -> None:
        d = self.data({at(2): {"sites": {"a": 1}}, at(1): {"sites": {"a": 1}}, at(0): {"sites": {"a": 1, "n": 2}}})
        self.assertEqual([(e["id"], e["kind"]) for e in d.events()], [("n", "listed")])

    def test_events(self) -> None:
        d = self.data({at(2): {"sites": {"a": 1, "b": 2}, "sites/korea": {"a": 50_000}}, at(1): {"sites": {"b": 1, "a": 2, "c": 3, "n": 4}, "sites/korea": {"a": 10_000}}})
        self.assertEqual({(e["id"], e["kind"]) for e in d.events()}, {("a", "band"), ("b", "first"), ("c", "entered"), ("n", "listed")})

    def test_a_chart_that_opens_has_no_newcomers(self) -> None:
        d = self.data({at(2): {"sites": {"a": 1}}, at(1): {"sites": {"a": 1}, "apps": {"b": 1, "c": 2}}})
        self.assertEqual(d.events()[0]["kind"], "listed")
        self.assertEqual(len(d.events()), 1)

    def test_since_is_the_start_of_the_current_stay(self) -> None:
        d = self.data({at(3): {"sites": {"a": 1}}, at(2): {"sites": {}}, at(1): {"sites": {"a": 1}}, at(0): {"sites": {"a": 1}}})
        self.assertIsNone(d.since("sites", "a"))  # a day without the chart says nothing
        d = self.data({at(3): {"sites": {"a": 1}}, at(2): {"sites": {"b": 1}}, at(1): {"sites": {"a": 1, "b": 2}}, at(0): {"sites": {"a": 1, "b": 2}}})
        self.assertEqual(d.since("sites", "a"), at(1))

    def test_our_first_day_is_nobodys_entry(self) -> None:
        d = self.data({at(1): {"sites": {"a": 1}}, at(0): {"sites": {"a": 1, "b": 2}}})
        self.assertIsNone(d.since("sites", "a"))
        self.assertEqual(d.since("sites", "b"), at(0))

    def test_new_on_a_level_chart(self) -> None:
        d = self.data({at(7): {"sites/world": {"a": 1}}}, ["a", "b"])
        self.assertEqual((d.entered("sites/world", "a"), d.entered("sites/world", "b")), (False, True))
        d.by_id["b"]["addedAt"] = at(2)  # we listed it this week; that is not its entry
        self.assertFalse(d.entered("sites/world", "b"))
        self.assertFalse(self.data({}, ["b"]).entered("sites/world", "b"))

    def test_each_list_has_its_own_first_place(self) -> None:
        rows = [((-9,), "w1", charts.rank.Place("tranco", 1, 9)), ((-5,), "k1", charts.rank.Place("crux_kr", 1, 5)), ((-2,), "w2", charts.rank.Place("tranco", 1, 2))]
        self.assertEqual([(n, r[1]) for n, r in charts.Data._per_list(rows)], [(1, "k1"), (1, "w1"), (2, "w2")])

    def test_a_band_is_split_by_the_months_before_and_equal_records_share_a_place(self) -> None:
        months = [date(2026, 9, 1), date(2026, 10, 1), date(2026, 11, 1)]
        d = charts.Data.__new__(charts.Data)
        d.web = [{"id": i} for i in "abcd"]
        d.series = {"crux_kr": {"_all": [(m, 1) for m in months], "a": [(months[2], 50_000)], "b": [(months[1], 50_000), (months[2], 50_000)],
                                "c": [(months[2], 50_000)], "d": [(months[2], 10_000)]}}
        d.places = {i: {"crux_kr": rank.Place("crux_kr", d.series["crux_kr"][i][-1][1])} for i in "abcd"}
        self.assertEqual([(n, r[1]["id"]) for n, r in d._bands()], [(1, "d"), (2, "b"), (3, "a"), (3, "c")])

    def test_the_month_before_is_named(self) -> None:
        import build
        p = charts.rank.Place("crux_kr", 50_000, 500_000, on=date(2027, 1, 1))
        self.assertIn("12월 상위 50만", build.moved(p, build.T["ko"], "ko"))
        self.assertIn("Top 500K in Dec", build.moved(p, build.T["en"], "en"))

    def test_play_steps(self) -> None:
        self.assertEqual([charts.bucket(n) for n in (9, 49_999, 50_000, 171_903)], [0, 10_000, 50_000, 100_000])


class Guard(unittest.TestCase):
    old = {"listed": [str(n) for n in range(100)], "month": "2026-11-01", "stale": [], "top10": {"sites": [str(n) for n in range(10)]}}

    def test_a_normal_day_passes(self) -> None:
        self.assertEqual(guard.worries(self.old | {"top10": {"sites": [str(n) for n in range(3, 13)]}}, self.old), [])

    def test_products_taken_down_on_purpose_do_not_count(self) -> None:
        less = self.old | {"listed": self.old["listed"][:93]}
        self.assertTrue(guard.worries(less, self.old))
        self.assertEqual(guard.worries(less, self.old, {str(n) for n in range(93, 100)}), [])

    def test_a_broken_day_is_stopped(self) -> None:
        self.assertTrue(guard.worries(self.old | {"listed": self.old["listed"][:90]}, self.old))
        self.assertTrue(guard.worries(self.old | {"top10": {"sites": []}}, self.old))
        self.assertEqual(guard.worries(self.old | {"top10": {"sites": []}, "stale": ["sites"]}, self.old), [])
        shuffled = self.old | {"top10": {"sites": [str(n) for n in range(50, 60)]}}
        self.assertTrue(guard.worries(shuffled, self.old))
        self.assertEqual(guard.worries(shuffled | {"month": "2026-12-01"}, self.old), [])


class YouTube(unittest.TestCase):
    def test_hidden_missing_and_private(self) -> None:
        content = [{"id": "v", "type": "post", "platform": "youtube", "embedId": "a" * 11}, {"id": "gone", "type": "post", "platform": "youtube", "embedId": "b" * 11},
                   {"id": "ch", "type": "account", "platform": "youtube", "embedId": "a" * 11}, {"id": "ig", "type": "post", "platform": "instagram"}]
        channel = "UC" + "x" * 22
        answers = {"videos": {"a" * 11: {"snippet": {"channelId": channel, "title": "t", "channelTitle": "c"}, "status": {"privacyStatus": "public"}, "statistics": {"viewCount": "5"}}},
                   "channels": {channel: {"snippet": {"title": "c", "thumbnails": {}}, "statistics": {"hiddenSubscriberCount": True, "subscriberCount": "0"}}}}
        real, youtube.ask = youtube.ask, lambda kind, key, ids, part: answers[kind]
        try:
            got = youtube.read(content, "k")
        finally:
            youtube.ask = real
        self.assertEqual((got["v"]["views"], got["v"]["likes"]), (5, None))
        self.assertEqual(got["gone"], {"gone": True})
        self.assertRaises(ValueError, youtube.check, {str(n): {"gone": n < 3} for n in range(10)})
        youtube.check({str(n): {"gone": n < 2} for n in range(10)})
        self.assertIsNone(got["ch"]["subscribers"])
        self.assertNotIn("ig", got)


if __name__ == "__main__":
    unittest.main()
