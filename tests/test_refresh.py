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

    def test_ratings_come_from_the_linked_store(self):
        self.assertEqual(refresh.store_country("https://apps.apple.com/cn/app/x/id1"), "cn")
        self.assertEqual(refresh.store_country("https://apps.apple.com/app/x/id1"), "us")

    def test_install_buckets_keep_history(self):
        s = {"figures": []}
        self.assertTrue(refresh.record(s, "play_installs_floor", 500, "Google Play", "u", "2026-12-25"))
        self.assertFalse(refresh.record(s, "play_installs_floor", 500, "Google Play", "u", "2027-01-01"))
        self.assertTrue(refresh.record(s, "play_installs_floor", 1000, "Google Play", "u", "2027-01-08"))
        self.assertEqual([(f["value"], f["asOf"]) for f in s["figures"]], [(500, "2027-01-01"), (1000, "2027-01-08")])

    def test_ratings_keep_one_current_row(self):
        s = {"figures": []}
        refresh.record(s, "ios_ratings", 5, "App Store", "u", "2026-12-25")
        refresh.record(s, "ios_ratings", 9, "App Store", "u", "2027-01-01")
        self.assertEqual([(f["value"], f["asOf"]) for f in s["figures"]], [(9, "2027-01-01")])

    def test_only_headlines_with_a_count_are_kept(self):
        for title in ("혼자 만든 앱에 30만명 몰렸다", "AI로 만든 앱, 앱스토어 1위", "Vibe coded game hits 1.2 million players", "AI app passes 50,000 paid users"):
            self.assertTrue(refresh.COUNTS.search(title), title)
        for title in ("10 Best AI App Builders of 2026", "This $99 phone has a vibe-codable OS", "바이브코딩 스타트업 3억 달러 투자"):
            self.assertFalse(refresh.COUNTS.search(title), title)

    def test_a_dropped_connection_does_not_end_the_run_or_touch_good_data(self):
        def drop(*_):
            raise ConnectionResetError
        saved = refresh.fetch, refresh.status, refresh.RETRY_SECONDS
        refresh.fetch, refresh.status, refresh.RETRY_SECONDS = drop, drop, 0
        try:
            figure = {"metric": "play_installs_floor", "value": 500, "asOf": "2026-12-25", "trust": "store"}
            s = {"id": "a", "name": "A", "url": "https://example.com", "figures": [dict(figure)],
                 "stores": {"play": "https://play.google.com/x", "ios": "https://apps.apple.com/kr/app/id1"}}
            self.assertEqual(refresh.update(s, "2027-01-04"), [])
            self.assertEqual(s["figures"], [figure])
            self.assertEqual(s["urlStatus"], "ConnectionResetError")
        finally:
            refresh.fetch, refresh.status, refresh.RETRY_SECONDS = saved

    def test_news_titles_cannot_inject(self):
        link = "https://news.google.com/rss/articles/abc?oc=5"
        line = refresh.news_line("hi @someone\n# x](https://evil.example) <img src=x> `a`", link)
        self.assertNotIn("\n", line)
        self.assertNotIn("@someone", line)
        self.assertNotIn("<img", line)
        self.assertNotIn("x](https://evil", line)
        self.assertIsNone(refresh.news_line("t", "https://evil.example/news.google.com/"))
        self.assertIsNone(refresh.news_line("t", "javascript:alert(1)"))


if __name__ == "__main__":
    unittest.main()
