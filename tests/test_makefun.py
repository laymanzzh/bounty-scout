import gzip
import json
import sys
import types
import unittest
import urllib.error
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bounty_scout.briefing import template_brief
from bounty_scout.makefun import API, fetch_competitions
from bounty_scout.scoring import rank


def _make_comp(slug, pot="50.00", subs=100, places=10, fee=None, deadline="2026-12-31T00:00:00.000Z"):
    return {
        "slug": slug,
        "title": f"Comp {slug}",
        "url": f"/bounty/{slug}",
        "deadline": deadline,
        "submissionCount": subs,
        "paidPlaces": places,
        "entryFeeUsd": fee,
        "potUsd": pot,
    }


class _FakeUrllibResponse:
    def __init__(self, payload, use_gzip=False):
        raw = json.dumps(payload).encode("utf-8")
        if use_gzip:
            raw = gzip.compress(raw)
            self.headers = {"Content-Encoding": "gzip"}
        else:
            self.headers = {}
        self._raw = raw

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def _fake_requests_module(handler):
    mod = types.ModuleType("requests")

    class RequestException(Exception):
        pass

    class HTTPError(RequestException):
        def __init__(self, status_code):
            super().__init__(f"HTTP {status_code}")
            self.response = types.SimpleNamespace(status_code=status_code)

    class _Resp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def raise_for_status(self):
            if self.status_code >= 400:
                raise HTTPError(self.status_code)

        def json(self):
            return self._payload

    def get(url, headers=None, timeout=30):
        status_code, payload = handler(url, headers, timeout)
        return _Resp(status_code, payload)

    mod.RequestException = RequestException
    mod.HTTPError = HTTPError
    mod.get = get
    return mod


class TestMakefunPagination(unittest.TestCase):
    def test_follows_next_cursor_across_all_pages_and_deduplicates(self):
        seen_urls = []
        pages = {
            None: {
                "items": [_make_comp(f"p1-{i}") for i in range(100)],
                "next_cursor": "cursor=2&x",
            },
            "cursor=2&x": {
                "items": [_make_comp("p1-99"), _make_comp("p2-0"), _make_comp("p2-1")],
                "next_cursor": "cursor3",
            },
            "cursor3": {
                "items": [_make_comp("p3-0")],
                "next_cursor": None,
            },
        }

        def fake_urlopen(req, timeout=30):
            seen_urls.append(req.full_url)
            cursor = dict(
                urllib.parse.parse_qsl(urllib.parse.urlsplit(req.full_url).query)
            ).get("cursor")
            return _FakeUrllibResponse(pages[cursor], use_gzip=(cursor == "cursor3"))

        with patch.dict(sys.modules, {"requests": None}), \
             patch("urllib.request.urlopen", side_effect=fake_urlopen):
            comps = fetch_competitions(backoff=0)

        self.assertEqual(len(comps), 103)
        self.assertEqual(comps[0]["slug"], "p1-0")
        self.assertEqual(comps[100]["slug"], "p2-0")
        self.assertEqual(comps[-1]["slug"], "p3-0")
        self.assertEqual(seen_urls[0], API)
        self.assertIn("status=open", seen_urls[1])
        self.assertIn("limit=100", seen_urls[1])
        self.assertIn("cursor=cursor%3D2%26x", seen_urls[1])

    def test_stops_on_repeated_cursor_and_respects_max_pages(self):
        def fake_urlopen(req, timeout=30):
            cursor = dict(
                urllib.parse.parse_qsl(urllib.parse.urlsplit(req.full_url).query)
            ).get("cursor")
            if cursor is None:
                return _FakeUrllibResponse({"items": [_make_comp("a")], "next_cursor": "c1"})
            return _FakeUrllibResponse({"items": [_make_comp("b")], "next_cursor": "c1"})

        with patch.dict(sys.modules, {"requests": None}), \
             patch("urllib.request.urlopen", side_effect=fake_urlopen):
            comps = fetch_competitions(backoff=0)

        self.assertEqual([c["slug"] for c in comps], ["a", "b"])

        calls = 0

        def infinite_urlopen(req, timeout=30):
            nonlocal calls
            calls += 1
            return _FakeUrllibResponse({
                "items": [_make_comp(f"item-{calls}")],
                "nextCursor": f"cur-{calls}",
            })

        with patch.dict(sys.modules, {"requests": None}), \
             patch("urllib.request.urlopen", side_effect=infinite_urlopen):
            capped = fetch_competitions(backoff=0, max_pages=3)

        self.assertEqual(calls, 3)
        self.assertEqual(len(capped), 3)

    def test_retries_transient_errors_and_fails_fast_on_404(self):
        attempts = 0

        def flaky_urlopen(req, timeout=30):
            nonlocal attempts
            attempts += 1
            if attempts < 3:
                raise urllib.error.HTTPError(req.full_url, 503, "Unavailable", {}, None)
            return _FakeUrllibResponse({"items": [_make_comp("ok")], "next_cursor": None})

        with patch.dict(sys.modules, {"requests": None}), \
             patch("urllib.request.urlopen", side_effect=flaky_urlopen):
            comps = fetch_competitions(max_retries=3, backoff=0)

        self.assertEqual(attempts, 3)
        self.assertEqual([c["slug"] for c in comps], ["ok"])

        not_found_calls = 0

        def not_found_urlopen(req, timeout=30):
            nonlocal not_found_calls
            not_found_calls += 1
            raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, None)

        with patch.dict(sys.modules, {"requests": None}), \
             patch("urllib.request.urlopen", side_effect=not_found_urlopen):
            with self.assertRaises(urllib.error.HTTPError):
                fetch_competitions(max_retries=3, backoff=0)

        self.assertEqual(not_found_calls, 1)

    def test_requests_path_retries_502_and_paginates(self):
        calls = 0

        def handler(url, headers, timeout):
            nonlocal calls
            calls += 1
            cursor = dict(
                urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query)
            ).get("cursor")
            if calls == 1:
                return 502, {"error": "bad gateway"}
            if cursor is None:
                return 200, {"items": [_make_comp("r1")], "next_cursor": "next"}
            return 200, {"items": [_make_comp("r2")], "next_cursor": ""}

        fake_req = _fake_requests_module(handler)
        with patch.dict(sys.modules, {"requests": fake_req}):
            comps = fetch_competitions(max_retries=3, backoff=0)

        self.assertEqual(calls, 3)
        self.assertEqual([c["slug"] for c in comps], ["r1", "r2"])

    def test_validation_errors(self):
        with self.assertRaises(ValueError):
            fetch_competitions(url="ftp://make.fun/api")
        with self.assertRaises(ValueError):
            fetch_competitions(timeout=0)
        with self.assertRaises(ValueError):
            fetch_competitions(max_pages=0)

        with patch.dict(sys.modules, {"requests": None}), \
             patch("urllib.request.urlopen", return_value=_FakeUrllibResponse(["not-a-dict"])):
            with self.assertRaises(ValueError):
                fetch_competitions(backoff=0)

        with patch.dict(sys.modules, {"requests": None}), \
             patch("urllib.request.urlopen", return_value=_FakeUrllibResponse({"items": "bad"})):
            with self.assertRaises(ValueError):
                fetch_competitions(backoff=0)

    def test_pipeline_ranks_page2_competitions_and_reports_full_count(self):
        page1_items = [_make_comp(f"p1-{i}", pot="10.00", subs=500, places=5) for i in range(100)]
        page2_items = [_make_comp(f"p2-{i}", pot="10.00", subs=500, places=5) for i in range(29)]
        page2_items.append(_make_comp("page2-gem", pot="500.00", subs=50, places=25))

        def fake_urlopen(req, timeout=30):
            cursor = dict(
                urllib.parse.parse_qsl(urllib.parse.urlsplit(req.full_url).query)
            ).get("cursor")
            if cursor is None:
                return _FakeUrllibResponse({"items": page1_items, "next_cursor": "p2"})
            return _FakeUrllibResponse({"items": page2_items, "next_cursor": None})

        with patch.dict(sys.modules, {"requests": None}), \
             patch("urllib.request.urlopen", side_effect=fake_urlopen):
            comps = fetch_competitions(backoff=0)

        self.assertEqual(len(comps), 130)
        ranked = rank(comps, now=datetime(2026, 12, 28, tzinfo=timezone.utc))
        self.assertEqual(ranked[0]["slug"], "page2-gem")
        brief = template_brief(ranked, f"make.fun 公开 API（status=open，共 {len(comps)} 场）")
        self.assertIn("共 130 场", brief)
        self.assertIn("Comp page2-gem", brief)


if __name__ == "__main__":
    unittest.main()
