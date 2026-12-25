from __future__ import annotations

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


if __name__ == "__main__":
    unittest.main()
