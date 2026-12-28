"""make.fun 公开 API 客户端：只读 competitions 列表，带重试和退避。"""
import gzip
import json
import logging
import time
import urllib.request

from .config import MAKEFUN_API, MAKEFUN_TIMEOUT, MAKEFUN_RETRIES, MAKEFUN_BACKOFF

log = logging.getLogger("bounty_scout")

API = MAKEFUN_API


def _fetch_once(url, timeout):
    headers = {
        "Accept": "application/json",
        "User-Agent": "bounty-scout/0.1",
    }
    try:
        import requests  # 有就用（代理/chunked 更稳），没有走标准库
        resp = requests.get(url, headers=headers, timeout=timeout)
        data = resp.json()
    except ImportError:
        req = urllib.request.Request(
            url, headers={**headers, "Accept-Encoding": "gzip"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
        data = json.loads(raw)
    return data.get("items", [])


def fetch_competitions(url=API, timeout=None, retries=None, backoff=None):
    """抓取比赛列表，失败时按指数退避重试。

    返回 items 列表；全部重试耗尽后抛出最后一次异常。
    """
    timeout = timeout or MAKEFUN_TIMEOUT
    retries = retries if retries is not None else MAKEFUN_RETRIES
    backoff = backoff if backoff is not None else MAKEFUN_BACKOFF

    last_err = None
    for attempt in range(retries):
        try:
            items = _fetch_once(url, timeout)
            if items:
                return items
            log.warning("API 返回空列表，尝试 %d/%d", attempt + 1, retries)
        except Exception as e:
            last_err = e
            log.warning("抓取失败（尝试 %d/%d）：%s", attempt + 1, retries, e)
        if attempt < retries - 1:
            time.sleep(backoff * (2 ** attempt))
    raise last_err or RuntimeError("未知错误：抓取返回空且无异常")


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
