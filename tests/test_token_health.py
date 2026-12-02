import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import token_health as th  # noqa: E402

KST = th.KST


class TokenHealthTests(unittest.TestCase):
    def test_threads_ok_far_expiry(self):
        now = dt.datetime(2026, 12, 2, 10, 0, tzinfo=KST)
        exp = int(dt.datetime(2027, 1, 29, 19, 33, tzinfo=KST).timestamp())
        with patch.object(th, "_http_json", return_value=(200, {"data": {"is_valid": True, "expires_at": exp}})):
            self.assertIsNone(th.check_threads("Couple Threads", "tok", now))

    def test_threads_warns_under_14_days(self):
        now = dt.datetime(2026, 12, 2, 10, 0, tzinfo=KST)
        exp = int(dt.datetime(2026, 12, 15, 9, 38, tzinfo=KST).timestamp())
        with patch.object(th, "_http_json", return_value=(200, {"data": {"is_valid": True, "expires_at": exp}})):
            msg = th.check_threads("AVOIR Threads", "tok", now)
        self.assertIsNotNone(msg)
        self.assertIn("2026-12-15 09:38", msg)
        self.assertIn("threshold 14", msg)

    def test_threads_invalid(self):
        now = dt.datetime(2026, 12, 2, 10, 0, tzinfo=KST)
        with patch.object(th, "_http_json", return_value=(200, {"data": {"is_valid": False}})):
            msg = th.check_threads("Threadssis Threads", "tok", now)
        self.assertIn("not valid", msg)

    def test_youtube_ok(self):
        with patch.object(th, "_http_json", return_value=(200, {"access_token": "ya29.abc", "expires_in": 3600})):
            self.assertIsNone(th.check_youtube("Couple YouTube", "id", "sec", "ref"))

    def test_youtube_invalid_grant(self):
        with patch.object(th, "_http_json", return_value=(400, {"error": "invalid_grant", "error_description": "expired"})):
            msg = th.check_youtube("Couple YouTube", "id", "sec", "ref")
        self.assertIn("invalid_grant", msg)
        self.assertNotIn("expired", msg)  # do not leak descriptions

    def test_collect_missing_required(self):
        problems = th.collect_problems(env_get=lambda _k: "")
        titles = set(problems)
        self.assertIn("[token-health] missing THREADS_AVOIR", titles)
        self.assertIn("[token-health] missing THREADS_SISTERS", titles)
        self.assertIn("[token-health] missing THREADS_COUPLE", titles)
        self.assertIn("[token-health] missing YT_COUPLE", titles)
        self.assertIn("[token-health] missing YT_SISTERS", titles)
        self.assertIn("[token-health] missing YT_MANNA", titles)
        # optional channels should not be required
        self.assertFalse(any("YT_HEYSWEET" in t or "YT_AVOIR" in t for t in titles if "missing" in t))

    def test_collect_optional_youtube_checked_when_set(self):
        env = {
            "THREADS_AVOIR": "t1",
            "THREADS_SISTERS": "t2",
            "THREADS_COUPLE": "t3",
            "YT_CLIENT_ID": "cid",
            "YT_CLIENT_SECRET": "csec",
            "YT_COUPLE": "r1",
            "YT_SISTERS": "r2",
            "YT_MANNA": "r3",
            "YT_HEYSWEET": "r4",
        }
        now = dt.datetime(2026, 12, 2, 10, 0, tzinfo=KST)
        far = int(dt.datetime(2027, 2, 1, tzinfo=KST).timestamp())

        def fake_http(method, url, data=None, headers=None, timeout=30):
            if "debug_token" in url:
                return 200, {"data": {"is_valid": True, "expires_at": far}}
            return 400, {"error": "invalid_grant"}

        with patch.object(th, "_http_json", side_effect=fake_http):
            problems = th.collect_problems(env_get=env.get, now=now)
        self.assertIn("[token-health] Couple YouTube", problems)
        self.assertIn("[token-health] heysweeT YouTube", problems)
        self.assertNotIn("[token-health] missing THREADS_AVOIR", problems)


if __name__ == "__main__":
    unittest.main()
