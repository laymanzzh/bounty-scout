#!/usr/bin/env python3
"""Bounty Scout 入口：抓免费赛 → 打分排序 → 生成简报 → 落盘/上传/开 issue。

用法：python3 main.py [--sample] [--no-sinks] [--top N] [--category CAT] [--retries N] [--json]
  --sample    用内置样例数据（离线自测，简报会明确标注 SAMPLE）
  --no-sinks  不尝试 Box/GitHub（默认未配置时也会自动跳过）
  --top N     只输出前 N 个推荐（默认全部）
  --category CAT  只输出指定分类的赛事
  --retries N  API 抓取失败时重试 N 次（默认 3 次）
  --json      输出 JSON 而非 Markdown 简报
"""
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bounty_scout.briefing import make_briefing
from bounty_scout.makefun import SAMPLE, fetch_competitions
from bounty_scout.scoring import rank
from bounty_scout.sinks import open_github_issue, upload_to_box

ROOT = Path(__file__).parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--no-sinks", action="store_true")
    ap.add_argument("--top", type=int, default=0, help="只输出前 N 个推荐（默认全部）")
    ap.add_argument("--category", type=str, default=None, help="只输出指定分类的赛事")
    ap.add_argument("--retries", type=int, default=3, help="API 抓取失败时重试 N 次（默认 3 次）")
    ap.add_argument("--json", action="store_true", help="输出 JSON 而非 Markdown 简报")
    args = ap.parse_args()

    if args.sample:
        comps, source = SAMPLE, "内置样例数据（SAMPLE，非真实比赛）"
    else:
        last_err = None
        for attempt in range(args.retries):
            try:
                comps = fetch_competitions()
                source = f"make.fun 公开 API（status=open，共 {len(comps)} 场）"
                break
            except Exception as e:
                last_err = e
                if attempt < args.retries - 1:
                    time.sleep(1 << attempt)
                    continue
        else:
            print(f"[warn] 抓取失败（{last_err}），降级样例数据")
            comps, source = SAMPLE, "内置样例数据（SAMPLE，真实 API 抓取失败降级）"

    ranked = rank(comps)

    if args.category:
        ranked = [c for c in ranked if c.get("category", "").lower() == args.category.lower()]

    if args.top > 0:
        ranked = ranked[:args.top]

    print(f"抓到 {len(comps)} 场，过滤付费/截止后剩 {len(ranked)} 场免费在办赛")
    for c in ranked[:5]:
        print(f"  {c['_score']:>7}  {c['title'][:60]}  pot=${c['_pot']:.0f} "
              f"places={c['_places']} subs={c['_subs']} crowd={c['_crowd']}x {c['_verdict']}")

    md, mode = make_briefing(ranked, source)
    print(f"简报模式：{mode}")

    out_dir = ROOT / "briefings"
    out_dir.mkdir(exist_ok=True)

    if args.json:
        out = {
            "source": source,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_fetched": len(comps),
            "total_free_active": len(ranked),
            "competitions": ranked,
        }
        fname = f"briefing-{datetime.now(timezone.utc):%Y-%m-%d}.json"
        (out_dir / fname).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"简报已写入 briefings/{fname}（{len(json.dumps(out, ensure_ascii=False))} 字符）")
    else:
        fname = f"briefing-{datetime.now(timezone.utc):%Y-%m-%d}.md"
        (out_dir / fname).write_text(md, encoding="utf-8")
        print(f"简报已写入 briefings/{fname}（{len(md)} 字符）")

    if not args.no_sinks:
        print(upload_to_box(fname, md))
        print(open_github_issue(f"Bounty Scout 简报 {fname[9:-3]}", md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
