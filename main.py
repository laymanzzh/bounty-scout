#!/usr/bin/env python3
"""Bounty Scout 入口：抓免费赛 → 打分排序 → 生成简报 → 落盘/上传/开 issue。

用法：python3 main.py [--sample] [--no-sinks]
  --sample    用内置样例数据（离线自测，简报会明确标注 SAMPLE）
  --no-sinks  不尝试 Box/GitHub（默认未配置时也会自动跳过）
"""
import argparse
import sys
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
    args = ap.parse_args()

    if args.sample:
        comps, source = SAMPLE, "内置样例数据（SAMPLE，非真实比赛）"
    else:
        try:
            comps = fetch_competitions()
            stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            source = f"make.fun 公开 API（status=open，全部分页共 {len(comps)} 场；抓取时间 {stamp}）"
        except Exception as e:
            print(f"[warn] 抓取失败（{e}），降级样例数据")
            comps, source = SAMPLE, "内置样例数据（SAMPLE，真实 API 抓取失败降级）"

    ranked = rank(comps)
    print(f"抓到 {len(comps)} 场，过滤付费/截止后剩 {len(ranked)} 场免费在办赛")
    for c in ranked[:5]:
        print(f"  {c['_score']:>7}  {c['title'][:60]}  pot=${c['_pot']:.0f} "
              f"places={c['_places']} subs={c['_subs']} crowd={c['_crowd']}x {c['_verdict']}")

    md, mode = make_briefing(ranked, source)
    print(f"简报模式：{mode}")
    out_dir = ROOT / "briefings"
    out_dir.mkdir(exist_ok=True)
    fname = f"briefing-{datetime.now(timezone.utc):%Y-%m-%d}.md"
    (out_dir / fname).write_text(md, encoding="utf-8")
    print(f"简报已写入 briefings/{fname}（{len(md)} 字符）")

    if not args.no_sinks:
        print(upload_to_box(fname, md))
        print(open_github_issue(f"Bounty Scout 简报 {fname[9:-3]}", md))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
