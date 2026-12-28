#!/usr/bin/env python3
"""Bounty Scout 入口：抓免费赛 → 打分排序 → 生成简报 → 落盘/上传/开 issue。

用法：
  python3 main.py                      真实数据：抓 make.fun 公开 API → briefings/briefing-YYYY-MM-DD.md
  python3 main.py --sample            离线样例自测（简报会明确标注 SAMPLE）
  python3 main.py --no-sinks          不尝试 Box/GitHub 落盘
  python3 main.py --config .env       指定配置文件路径
  python3 main.py --verbose           输出详细日志
  python3 main.py --dry-run           不真正上传/开 issue，只演示
"""
import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from bounty_scout.config import load_env
from bounty_scout.briefing import make_briefing
from bounty_scout.makefun import SAMPLE, fetch_competitions
from bounty_scout.scoring import rank
from bounty_scout.sinks import open_github_issue, upload_to_box

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("bounty_scout")


def main():
    ap = argparse.ArgumentParser(description="Bounty Scout 每日免费赏金简报")
    ap.add_argument("--sample", action="store_true",
                    help="用内置样例数据（离线自测，简报会明确标注 SAMPLE）")
    ap.add_argument("--no-sinks", action="store_true",
                    help="不尝试 Box/GitHub 落盘（默认未配置时也会自动跳过）")
    ap.add_argument("--config", type=str, default=None,
                    help="指定 .env 配置文件路径（默认 .env）")
    ap.add_argument("--verbose", action="store_true",
                    help="输出详细调试日志")
    ap.add_argument("--dry-run", action="store_true",
                    help="不真正上传/开 issue，只演示流程")
    args = ap.parse_args()

    if args.verbose:
        logging.getLogger("bounty_scout").setLevel(logging.DEBUG)
    if args.dry_run:
        import os
        os.environ["DRY_RUN"] = "true"

    load_env(args.config)

    if args.sample:
        comps, source = SAMPLE, "内置样例数据（SAMPLE，非真实比赛）"
    else:
        try:
            comps = fetch_competitions()
            source = f"make.fun 公开 API（status=open，共 {len(comps)} 场）"
            log.info(source)
        except Exception as e:
            log.error("抓取失败：%s，降级样例数据", e)
            comps, source = SAMPLE, "内置样例数据（SAMPLE，真实 API 抓取失败降级）"

    ranked = rank(comps)
    log.info("过滤付费/截止后剩 %d 场免费在办赛（共抓取 %d 场）", len(ranked), len(comps))

    md, mode = make_briefing(ranked, source)
    log.info("简报模式：%s", mode)

    out_dir = ROOT / "briefings"
    out_dir.mkdir(exist_ok=True)
    fname = f"briefing-{datetime.now(timezone.utc):%Y-%m-%d}.md"
    (out_dir / fname).write_text(md, encoding="utf-8")
    log.info("简报已写入 briefings/%s（%d 字符）", fname, len(md))

    if not args.no_sinks:
        log.info(upload_to_box(fname, md))
        log.info(open_github_issue(f"Bounty Scout 简报 {fname[9:-3]}", md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
