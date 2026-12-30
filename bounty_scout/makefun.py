"""make.fun 公开 API 客户端：只读 competitions 列表，无需 key。"""
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://make.fun/api/competitions?status=open&limit=100"


def _with_cursor(url, cursor):
    if cursor in (None, ""):
        return url
    parts = urllib.parse.urlsplit(url)
    query = [
        (k, v)
        for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        if k != "cursor"
    ]
    query.append(("cursor", str(cursor)))
    return urllib.parse.urlunsplit(
        parts._replace(query=urllib.parse.urlencode(query))
    )


def _is_retryable(exc):
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code == 429 or exc.code >= 500
    if isinstance(exc, (urllib.error.URLError, TimeoutError, ConnectionError)):
        return True
    try:
        import requests
        if isinstance(exc, requests.HTTPError):
            status = exc.response.status_code if exc.response is not None else None
            return status is None or status == 429 or status >= 500
        if isinstance(exc, requests.RequestException):
            return True
    except ImportError:
        pass
    return False


def _fetch_page(url, timeout=30):
    headers = {
        "Accept": "application/json",
        "User-Agent": "bounty-scout/0.1 (Fly Hack-mas)",
    }
    try:
        import requests  # 有就用（代理/chunked 更稳），没有走标准库
        resp = requests.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
    except ImportError:
        req = urllib.request.Request(
            url, headers={**headers, "Accept-Encoding": "gzip"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            if (resp.headers.get("Content-Encoding") or "").lower() == "gzip":
                raw = gzip.decompress(raw)
        data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"Unexpected API response type: {type(data).__name__}")
    return data


def _fetch_page_with_retry(url, timeout=30, max_retries=3, backoff=0.5):
    attempts = max(int(max_retries), 1)
    for attempt in range(attempts):
        try:
            return _fetch_page(url, timeout=timeout)
        except Exception as exc:
            if attempt >= attempts - 1 or not _is_retryable(exc):
                raise
            if backoff > 0:
                time.sleep(backoff * (2 ** attempt))


def fetch_competitions(url=API, timeout=30, max_retries=3, backoff=0.5, max_pages=100):
    if not isinstance(url, str) or not url:
        raise ValueError(f"Invalid API URL: {url!r}")
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError(f"Invalid API URL: {url!r}")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    if max_pages <= 0:
        raise ValueError("max_pages must be positive")

    items = []
    seen_ids = set()
    seen_cursors = set()
    initial_cursor = dict(
        urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    ).get("cursor")
    if initial_cursor not in (None, ""):
        seen_cursors.add(initial_cursor)
    cursor = None

    for _ in range(max_pages):
        page_url = _with_cursor(url, cursor)
        data = _fetch_page_with_retry(
            page_url, timeout=timeout, max_retries=max_retries, backoff=backoff
        )
        page_items = data.get("items")
        if page_items is None:
            page_items = []
        if not isinstance(page_items, list):
            raise ValueError(
                f"Expected 'items' to be a list, got {type(page_items).__name__}"
            )

        for item in page_items:
            if not isinstance(item, dict):
                raise ValueError(
                    f"Expected competition item to be a dict, got {type(item).__name__}"
                )
            slug = item.get("slug")
            comp_id = item.get("id")
            key = slug if slug not in (None, "") else comp_id
            if key not in (None, ""):
                if key in seen_ids:
                    continue
                seen_ids.add(key)
            items.append(item)

        next_cursor = data.get("next_cursor")
        if next_cursor is None:
            next_cursor = data.get("nextCursor")
        if next_cursor in (None, ""):
            break
        cursor_key = str(next_cursor)
        if cursor_key in seen_cursors:
            break
        seen_cursors.add(cursor_key)
        cursor = cursor_key

    return items


# 网络不可达时的降级样例（明确标注 sample，字段结构与真实 API 一致）
SAMPLE = [
    {"slug": "sample-game-jam", "title": "[SAMPLE] Cozy Game Jam",
     "url": "/bounty/sample-game-jam", "deadline": "2099-01-01T00:00:00.000Z",
     "submissionCount": 120, "paidPlaces": 50, "entryFeeUsd": None,
     "potUsd": "500.00", "category": "Games"},
    {"slug": "sample-crowded", "title": "[SAMPLE] Mega Crowded Contest",
     "url": "/bounty/sample-crowded", "deadline": "2099-01-01T00:00:00.000Z",
     "submissionCount": 18000, "paidPlaces": 50, "entryFeeUsd": None,
     "potUsd": "500.00", "category": "Games"},
    {"slug": "sample-paid", "title": "[SAMPLE] Paid Entry Contest",
     "url": "/bounty/sample-paid", "deadline": "2099-01-01T00:00:00.000Z",
     "submissionCount": 10, "paidPlaces": 10, "entryFeeUsd": "1.00",
     "potUsd": "128.00", "category": "Games"},
]
