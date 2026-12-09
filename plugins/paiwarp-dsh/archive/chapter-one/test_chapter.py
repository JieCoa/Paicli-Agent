"""Regression check for the author's exact screenshot-only edit boundary."""
import tempfile
import unittest
from pathlib import Path

from chapter import ARTICLE, apply_urls, slots


class ScreenshotBoundary(unittest.TestCase):
    def test_only_three_url_spans_change(self):
        original = (Path(__file__).resolve().parents[2] / ARTICLE).read_bytes().replace(b"\n", b"\r\n")
        urls = ["https://cdn.paicoding.com/case/%s.png" % i for i in range(3)]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "chapter.md"
            path.write_bytes(original)
            apply_urls(path, original, urls)
            actual = path.read_bytes()
            for (start, end), url in zip(slots(original), urls):
                actual = actual.replace(url.encode(), original[start:end], 1)
            self.assertEqual(original, actual)
            with self.assertRaises(RuntimeError):
                apply_urls(path, original, urls)
