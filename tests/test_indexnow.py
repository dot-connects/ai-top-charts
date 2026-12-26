import unittest

from indexnow import digest, plan

PAGE = '<title>T</title><meta name="description" content="D"><main><h1>Chart</h1><svg><path d="M0 {n}"/></svg><p>No. {rank}</p></main><footer>Updated {day}</footer>'


class Plan(unittest.TestCase):
    def test_only_new_and_changed_pages_are_sent_and_dated(self):
        old = {"a/": ["h1", "2026-12-01"], "b/": ["h2", "2026-12-01"], "gone/": ["h9", "2026-11-01"]}
        state, send = plan({"a/": "h1", "b/": "changed", "c/": "new"}, old, "2026-12-26")
        self.assertEqual(send, ["b/", "c/"])
        self.assertEqual(state, {"a/": ["h1", "2026-12-01"], "b/": ["changed", "2026-12-26"], "c/": ["new", "2026-12-26"]})

    def test_a_page_already_sent_today_is_not_sent_again(self):
        state, send = plan({"a/": "third"}, {"a/": ["second", "2026-12-26"]}, "2026-12-26")
        self.assertEqual((state, send), ({"a/": ["third", "2026-12-26"]}, []))

    def test_same_build_twice_sends_nothing(self):
        state, _ = plan({"a/": "h1"}, {}, "2026-12-26")
        self.assertEqual(plan({"a/": "h1"}, state, "2026-12-27"), (state, []))

    def test_unknown_past_sends_nothing_but_first_run_sends_all(self):
        self.assertEqual(plan({"a/": "h1"}, None, "2026-12-26")[1], [])
        self.assertEqual(plan({"a/": "h1"}, {}, "2026-12-26")[1], ["a/"])


class Digest(unittest.TestCase):
    def test_the_date_in_the_footer_and_a_redrawn_chart_are_not_a_change(self):
        self.assertEqual(digest(PAGE.format(n=1, rank=3, day="26 Dec")), digest(PAGE.format(n=2, rank=3, day="27 Dec")))

    def test_a_new_rank_or_title_is_a_change(self):
        base = digest(PAGE.format(n=1, rank=3, day="26 Dec"))
        self.assertNotEqual(base, digest(PAGE.format(n=1, rank=4, day="26 Dec")))
        self.assertNotEqual(base, digest(PAGE.format(n=1, rank=3, day="26 Dec").replace("<title>T", "<title>New")))


if __name__ == "__main__":
    unittest.main()
