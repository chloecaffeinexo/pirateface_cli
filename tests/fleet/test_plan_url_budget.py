"""The plan request's URL stays under what the site front end accepts, and says so when it drops roots.

    uv run --frozen python -m unittest discover -s tests -t . -p "*.py" -v

What a mistake in this file costs: a plan request refused with a 414/520 that the runner reads as an
outage, so a node holding many hundreds of files never gets a plan again.
"""

import contextlib
import io
import unittest
import urllib.parse

from pirateface.fleet.plan import MAX_PLAN_URL_BYTES, _plan_url


class PlanURLBudget(unittest.TestCase):
    def url_for(self, holding, budget=1_000):
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stderr):
            url = _plan_url(budget, holding)
        return url, stderr.getvalue()

    def roots_sent(self, url):
        query = url.split("?", 1)[1]
        holding = urllib.parse.parse_qs(query).get("holding")
        return len(holding[0].split(",")) if holding else 0

    def test_a_small_holding_is_sent_whole_and_silently(self):
        roots = [f"{i:064x}" for i in range(5)]
        url, said = self.url_for(roots)
        self.assertEqual(self.roots_sent(url), 5)
        self.assertEqual(said, "")

    def test_the_encoded_url_is_what_is_measured_not_the_raw_roots(self):
        # 123 64-hex roots are 7,994 raw bytes, so a raw-length check passes them; encoded, the
        # separators alone add 244 bytes and the whole URL passes the limit. The measured URL must be
        # the thing bounded, whichever way it grows.
        roots = [f"{i:064x}" for i in range(123)]
        raw = ",".join(roots)
        url, _ = self.url_for(roots)
        self.assertGreater(len(urllib.parse.urlencode({"holding": raw})), MAX_PLAN_URL_BYTES)
        self.assertLessEqual(len(url), MAX_PLAN_URL_BYTES)

    def test_a_large_holding_keeps_only_what_fits(self):
        for width in (64, 40):
            with self.subTest(width=width):
                roots = [f"{i:0{width}x}" for i in range(1_000)]
                url, said = self.url_for(roots)
                self.assertLessEqual(len(url), MAX_PLAN_URL_BYTES)
                self.assertGreater(self.roots_sent(url), 0)
                self.assertIn("of 1000 held file roots", said)
                self.assertIn("not offered for eviction", said)

    def test_a_dropped_root_is_reported_never_silent(self):
        # A dropped root is also missing from the server's evict advice, so the cycle is not equivalent
        # to a full one and the user has to be told.
        roots = [f"{i:064x}" for i in range(200)]
        url, said = self.url_for(roots)
        sent = self.roots_sent(url)
        self.assertLess(sent, 200)
        self.assertIn(f"fits {sent} of 200", said)

    def test_an_oversized_single_root_sends_no_holding_parameter(self):
        url, _ = self.url_for(["a" * MAX_PLAN_URL_BYTES])
        self.assertNotIn("holding=", url)
        self.assertLessEqual(len(url), MAX_PLAN_URL_BYTES)

    def test_duplicates_are_sent_once(self):
        roots = ["a" * 64, "a" * 64, "b" * 64]
        url, said = self.url_for(roots)
        self.assertEqual(self.roots_sent(url), 2)
        self.assertEqual(said, "")


if __name__ == "__main__":
    unittest.main()
