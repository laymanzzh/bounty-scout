# Bounty Scout — 免费赏金猎手

住在 Fly Sprite 上的 personal agent，为 Fly.io Hack-mas 而建。它每天替独立开发者
扫描 make.fun 免费赏金赛，按「奖池 ÷ 拥挤度」排序（太挤的直接跳过、付费的不碰），
用免费模型写一页简报，存进 Box 并在 GitHub 开 issue 提醒。

**它不持有任何 API key。** 所有凭证都存在 Fly Connectors 里，Sprite 只通过
connector 网关调用——这正是 Hack-mas 的主题。

## 怎么跑

Python 3.10+，无必需依赖（装了 `requests` 会优先用它抓取，没有走标准库）。

```bash
python3 main.py            # 真实数据：抓 make.fun 公开 API → briefings/briefing-YYYY-MM-DD.md
python3 main.py --sample   # 离线样例自测（简报明确标注 SAMPLE）
python3 main.py --no-sinks           不尝试 Box/GitHub 落盘
python3 main.py --config .env        指定配置文件路径
python3 main.py --verbose            输出详细调试日志
python3 main.py --dry-run            不真正上传/开 issue，只演示流程
```

无模型 key 时自动降级为模板简报；Box/GitHub 未配置时自动跳过，不报错。

## 结构

| 文件 | 作用 |
|---|---|
| `main.py` | 入口：抓取 → 打分 → 简报 → 落盘 |
| `bounty_scout/config.py` | 从 .env 和环境变量读取配置，带默认值 |
| `bounty_scout/makefun.py` | make.fun 公开 API（`GET /api/competitions?status=open`，免 key）+ 样例降级，带重试退避 |
| `bounty_scout/scoring.py` | 打分：过滤付费/截止，奖池、名额、提交量、剩余时间 → 分数与判断 |
| `bounty_scout/model.py` | OpenAI 兼容模型调用（base_url/key 走环境变量） |
| `bounty_scout/briefing.py` | Markdown 简报（模型版优先，模板降级） |
| `bounty_scout/sinks.py` | Box 上传 + GitHub issue（凭据走环境变量） |
| `.env.example` | 全部环境变量名（无真实值） |

## Connector 用法（Sprite 上）

在 Fly 控制台组织 → Connectors 里添加三条连接，并只授权给本 Sprite：

1. **OpenRouter**（自带免费 key，`:free` 模型 50 次/天）：`MODEL_BASE_URL` 填
   网关地址 `http://sprite.internal/v1/gateway/openrouter/<connection_id>/v1`，
   `MODEL_API_KEY` 填网关凭证。key 本身只存在 connector 里。
2. **Box**（OAuth，只写指定文件夹）：`BOX_API_BASE` 填 Box connector 网关，
   简报文件上传到 `BOX_FOLDER_ID` 指定文件夹。
3. **GitHub**（OAuth，只开本仓库 issue）：`GITHUB_API_BASE` 填 GitHub connector
   网关，`GITHUB_REPO=owner/bounty-scout`。

Sprite 内可用 `sprite-env connectors list` 发现已授权的 connector。
本机直连调试时把 `*_BASE_URL` 换成服务商官方地址、填自己的 key 到 `.env`
（不要提交 `.env`，已在 `.gitignore`）。

## Demo 说明（60–90 秒）

1. 打开 Sprite 上的 Bounty Scout：「This agent lives on a Fly Sprite. It holds zero API keys.」
2. 运行 `python3 main.py`：实时拉取免费赛，打分排序，太挤的被标「太挤，跳过」。
3. 简报生成：OpenRouter 免费模型经 connector 写出 Top 推荐。
4. 切到 Box 看刚存入的简报文件；切到 GitHub 看新开的 issue。
5. 收尾：「Keys stay in Connectors. The agent just works.」@flydotio #Hackmas

## 不做什么

不自动报名参赛、不自动发帖、不抓需登录的平台、不接付费模型、不绑卡。
