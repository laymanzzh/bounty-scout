"""make.fun 公开 API 客户端：只读 competitions 列表，无需 key。

分页：API 返回 next_cursor，第一页 limit=100，之后带 cursor 继续取，直到没有
cursor 为止（当前开放赛约 130+ 场，只取第一页会漏掉三成）。

健壮：网络抖动时按指数退避重试；全部失败才抛，由上层降级到样例数据。
"""
import gzip
import urllib.parse
import json
import time
import urllib.error
import urllib.request

API = "https://make.fun/api/competitions?status=open&limit=100"
PAGE = 100
RETRIES = 3
BACKOFF = 1.5
TIMEOUT = 30


def _get(url, headers):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        raw = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
    return json.loads(raw)


def fetch_page(url, headers):
    """取一页，带指数退避重试；全部失败抛最后一个异常。"""
    last = None
    for attempt in range(RETRIES):
        try:
            return _get(url, headers)
        except Exception as e:  # 网络/TLS/5xx 一视同仁，退避后再试
            last = e
            if attempt + 1 < RETRIES:
                time.sleep(BACKOFF ** attempt)
    raise last


def fetch_competitions(api=API, timeout=TIMEOUT, limit=PAGE):
    """取全部开放比赛：翻完 next_cursor 再返回。"""
    headers = {"Accept": "application/json",
               "User-Agent": "bounty-scout/0.2 (Fly Hack-mas)"}
    items, cursor, pages = [], None, 0
    while True:
        url = api if cursor is None else f"{api}&cursor={urllib.parse.quote(cursor)}"
        data = fetch_page(url, headers)
        page_items = data.get("items", [])
        items.extend(page_items)
        pages += 1
        cursor = data.get("next_cursor")
        if not cursor or not page_items:
            break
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
