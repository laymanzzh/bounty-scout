"""打分：奖池 ÷ 拥挤度。复刻选赛教训——太挤的直接跳过，付费的不碰。"""
from datetime import datetime, timezone

from .config import LOG_LEVEL

import logging
log = logging.getLogger("bounty_scout")


def _deadline(c):
    d = c.get("deadline")
    if not d:
        return None
    try:
        return datetime.fromisoformat(d.replace("Z", "+00:00"))
    except ValueError:
        return None


def score(c, now=None):
    """返回 dict 或 None（None = 过滤掉：付费/已截止/无奖池）。"""
    now = now or datetime.now(timezone.utc)
    fee = c.get("entryFeeUsd")
    if fee not in (None, 0, "0", "0.00"):
        return None  # 付费赛不碰
    dl = _deadline(c)
    if dl is None or dl <= now:
        return None
    try:
        pot = float(c.get("potUsd") or c.get("rewardAmount") or 0)
    except (TypeError, ValueError):
        pot = 0
    if pot <= 0:
        return None
    places = max(int(c.get("paidPlaces") or 1), 1)
    subs = int(c.get("submissionCount") or 0)
    crowd = subs / places                      # 每个获奖名额要挤掉多少提交
    ev = pot / max(subs, 1)                    # 粗略期望值（美元/提交）
    hours_left = (dl - now).total_seconds() / 3600
    # 分数：期望值为主，拥挤度惩罚，剩余时间太短（<6h）降权
    s = ev * 100 / (1 + crowd / 100)
    if hours_left < 6:
        s *= 0.5
    verdict = "值得打" if crowd <= 200 else ("太挤，跳过" if crowd > 500 else "谨慎")
    log.debug("%s: pot=%.0f places=%d subs=%d crowd=%.1fx ev=%.3f hours=%.1f score=%.2f %s",
              c.get("title", "")[:50], pot, places, subs, crowd, ev, hours_left, s, verdict)
    return {**c, "_pot": pot, "_places": places, "_subs": subs,
            "_crowd": round(crowd, 1), "_ev": round(ev, 3),
            "_hours_left": round(hours_left, 1), "_score": round(s, 2),
            "_verdict": verdict}


def rank(competitions, now=None):
    scored = [r for c in competitions if (r := score(c, now))]
    return sorted(scored, key=lambda r: r["_score"], reverse=True)
