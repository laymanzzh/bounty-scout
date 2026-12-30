# 简报口径说明

这份简报的每个数字都能被读者自己复算出来。口径如下。

## 数据来源

`GET https://make.fun/api/competitions?status=open&limit=100`，带 `next_cursor` 一直翻到没有
cursor 为止——只取第一页会漏掉三成以上的开放赛（当前开放赛 131 场，第一页只有 100 场）。
抓取带 3 次指数退避重试；全部失败才降级到仓库内置的样例数据，并在简报里明确标注 SAMPLE。

## 各列的含义

| 列 | 口径 |
|---|---|
| 奖池 | `potUsd`（缺失时退回 `rewardAmount`），单位美元 |
| 获奖名额 | `paidPlaces`（至少按 1 计） |
| 提交量 | `submissionCount` |
| 拥挤度 | `submissionCount ÷ paidPlaces`——每个获奖名额要挤掉多少份提交 |
| 剩余 | 距 `deadline` 的小时数 |
| 判断 | 拥挤度 ≤ 200 为「值得打」；200–500 为「谨慎」；> 500 为「太挤，跳过」 |

## 过滤规则

只保留免费赛（`entryFeeUsd` 为空或 0）、未过截止时间（`deadline` 在未来）、奖池大于 0 的比赛。
付费赛不碰，已截止的不算。

## 排序

分数 = 期望值 ÷ (1 + 拥挤度 / 100)，其中期望值 = 奖池 ÷ max(提交量, 1)。
剩余时间少于 6 小时的分数再打五折。按分数从高到低排名。

## 复算

```bash
python3 main.py            # 实时抓取，写 briefings/briefing-YYYY-MM-DD.md
python3 main.py --sample   # 离线样例，简报会标注 SAMPLE
```

同样的数字可以直接对着 make.fun 的公开 API 核：
`curl -s 'https://make.fun/api/competitions?status=open&limit=100' | jq '.items | length'`
