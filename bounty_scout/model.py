"""模型简报：OpenAI 兼容接口，base_url/key 从环境变量读。

在 Fly Sprite 上运行时，MODEL_BASE_URL 指向 OpenRouter connector 网关，
key 存在 connector 里、不进 Sprite；本机直连 OpenRouter 时填
https://openrouter.ai/api/v1 + 自己的免费 key。无 key 时返回 None，
上层用模板简报降级，demo 不翻车。
"""
import json
import logging
import os
import urllib.request

from .config import MODEL_BASE_URL, MODEL_API_KEY, MODEL_NAME

log = logging.getLogger("bounty_scout")


def model_brief(ranked_top):
    if not MODEL_BASE_URL or not MODEL_API_KEY:
        log.info("未配置模型 key/base_url，使用模板简报降级")
        return None
    lines = [
        f"- {c['title']}: pot ${c['_pot']:.0f}, {c['_places']} paid places, "
        f"{c['_subs']} submissions, crowd {c['_crowd']}x, {c['_hours_left']}h left"
        for c in ranked_top
    ]
    prompt = (
        "You are Bounty Scout, a personal agent for an indie developer. "
        "Write a one-page bilingual (Chinese first, then English) briefing "
        "recommending which of these free bounty competitions to enter, "
        "based on prize pool vs crowding. Be concise and specific.\n\n"
        + "\n".join(lines)
    )
    body = json.dumps({
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 800,
    }).encode()
    req = urllib.request.Request(
        MODEL_BASE_URL.rstrip("/") + "/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {MODEL_API_KEY}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read())
        return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        log.warning("模型调用失败，降级模板简报：%s", e)
        return None
