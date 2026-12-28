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

    def test_a_builder_account_is_never_named_as_the_maker(self):
        good = {"maker": "Studio X", "makerSource": "https://x.example/about", "makerUrl": "https://x.example/"}
        told = lambda **more: core.problems([service(**{**good, **more})], TODAY)  # noqa: E731
        self.assertEqual(told(), [])
        self.assertTrue(told(makerSource=None))
        self.assertTrue(told(makerUrl="http://x.example/"))
        self.assertTrue(told(aiEvidence={"level": "full", "url": "https://example.com", "label": "x"}))

    def test_store_links_must_be_on_the_store(self):
        for link in ("javascript:alert(1)", "https://apps.apple.com.evil.example/x", "file:///etc/passwd"):
            self.assertIn("ios link", " ".join(core.problems([service(stores={"ios": link})], TODAY)))
        self.assertEqual(core.problems([service(stores={"ios": "https://apps.apple.com/kr/app/id1"})], TODAY), [])


class Categories(unittest.TestCase):
    def test_every_shown_product_has_exactly_one_of_four(self):
        from charts import GROUPS
        self.assertEqual(list(GROUPS), ["games", "play", "life", "tools"])
        for s in core.load():
            if s.get("use") and not s.get("closed"):
                self.assertEqual(sum(s["category"] in words for words in GROUPS.values()), 1, s["id"])

    def test_every_stored_word_has_a_group_and_unknown_words_still_fail(self):
        from charts import GROUPS
        self.assertEqual(sorted(w for words in GROUPS.values() for w in words), sorted(core.CATEGORIES))
        for word in ("놀거리", "생활", "games", None):
            self.assertIn("unknown category", " ".join(core.problems([service(category=word)], TODAY)), word)

    def test_the_new_year_link_shows_from_28_december_to_15_january(self):
        from build import in_season
        for day, shown in ((date(2026, 12, 27), False), (date(2026, 12, 28), True), (date(2027, 1, 1), True), (date(2027, 1, 15), True), (date(2027, 1, 16), False), (date(2027, 6, 30), False)):
            self.assertEqual(in_season(day), shown, day)

    def test_a_rank_is_rounded_so_that_within_stays_true(self):
        from build import within
        for rank, shown in [(148_875, 150_000), (150_000, 150_000), (150_001, 160_000), (832_600, 840_000), (1_117_823, 1_200_000), (87, 87), (5, 5), (101, 110), (999_999, 1_000_000)]:
            self.assertEqual(within(rank), shown)
            self.assertGreaterEqual(within(rank), rank)


class BuilderAddresses(unittest.TestCase):
    def test_one_month_low_in_the_list_waits_in_the_new_list(self) -> None:
        import build
        d = build.Site(core.load())
        months = [on for on, _ in d.series["crux_kr"]["_all"]]
        for _, r in d.charts["sites/korea"]:
            if r[1]["aiEvidence"].get("label") and r[2].value > 100_000:
                self.assertNotEqual([on for on, _ in d.series["crux_kr"][r[1]["id"]]], months[-1:], r[1]["id"])
        shown = {r[1]["id"] for k in ("sites/korea", "sites/new") for _, r in d.charts[k]}
        self.assertEqual({r[1]["id"] for _, r in d.stored["sites/korea"]} - shown, set())


class RegionButtons(unittest.TestCase):
    def test_korea_and_world_stay_on_every_site_and_app_list(self) -> None:
        import build
        d = build.Site(core.load())
        d.charts["apps/new-korea"] = []   # an empty list keeps its page and its button
        for lang in build.LANGS:
            for section in ("sites", "apps"):
                for where in build.VIEWS[section].values():
                    for place, key in where.items():
                        page = build.chart_page(key, d, build.Page(lang, key + "/"))
                        words = build.T[lang]["region"]
                        for side, text in words.items():
                            self.assertIn(f'{" aria-current=page" if side == place else ""}>{text}</a>', page, (lang, key))

    def test_an_average_is_never_called_a_rise(self) -> None:
        import rank
        self.assertEqual(rank.pace(409, "2026-09-21", date(2026, 12, 28), rank.RATING_MIN, 1), 4.2)
        self.assertIsNone(rank.pace(49, "2026-09-21", date(2026, 12, 28), rank.RATING_MIN, 1))


if __name__ == "__main__":
    unittest.main()
