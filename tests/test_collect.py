from __future__ import annotations

import gzip
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import collect


class Collect(unittest.TestCase):
    def test_fine_count_only_inside_its_bucket(self) -> None:
        self.assertEqual(collect.play_installs('x["100,000+",100000,171903,"100K+"]y'), 171903)
        self.assertEqual(collect.play_installs('["100,000+",100000,99,"100K+"]'), 100000)
        self.assertIsNone(collect.play_installs("<html>no data</html>"))

    def test_rank_never_belongs_to_somebody_else(self) -> None:
        s = [{"id": "a", "url": "https://www.example.com/x"}, {"id": "b", "url": "https://two.app/1"}, {"id": "c", "url": "https://two.app/2"},
             {"id": "d", "url": "https://play.google.com/store/apps/details?id=d"}, {"id": "e", "url": "https://www.bilibili.com/video/1"},
             {"id": "f", "url": "https://거지맵.com"}, {"id": "g", "url": None}]
        self.assertEqual(collect.hosts(s), {"a": "example.com", "f": "xn--v69ak0xskm.com"})

    def test_release_date_is_not_the_update_date(self) -> None:
        page = 'hl"]]],["Aug 1, 2025",[1754045960,0]],x,[["Oct 28, 2026",[1793176566,0]]]'
        self.assertEqual(collect.released(page), "2025-08-01")
        self.assertIsNone(collect.released('x"]],"145":[["Dec 22, 2026",[1797935123]]]'))

    def test_stops_when_a_source_is_down(self) -> None:
        good = (("2026-12-25", "a", "tranco"), 1)
        self.assertEqual(len(list(collect.until_down(iter([None] * 100)))), collect.GIVE_UP)
        self.assertEqual(len(list(collect.until_down(iter([None, None, good] * 20)))), 60)

    def test_changed_host_changes_the_fingerprint(self) -> None:
        self.assertNotEqual(collect.fingerprint({"a.com": "a"}), collect.fingerprint({"b.com": "a"}))

    def test_refuses_other_hosts_and_huge_files(self) -> None:
        for url in ("http://play.google.com/x", "https://example.com/", "file:///etc/passwd"):
            with self.assertRaises(ValueError):
                collect.get(url)
        with self.assertRaises(ValueError):
            collect.unzip(gzip.compress(b"0" * 5000), limit=1000)


if __name__ == "__main__":
    unittest.main()
