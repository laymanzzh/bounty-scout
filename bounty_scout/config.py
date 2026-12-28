"""Bounty Scout 配置：从 .env 和环境变量读取设置，带合理默认值。"""
import os
from pathlib import Path


def load_env(path=None):
    """把 .env 里的键值对注入环境变量（不覆盖已存在的）。"""
    if path is None:
        path = Path(__file__).resolve().parent.parent / ".env"
    path = Path(path)
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def get(name, default=None, cast=str):
    """读环境变量，缺失返回 default，按 cast 转换。"""
    raw = os.environ.get(name, default)
    if raw is None:
        return None
    try:
        return cast(raw)
    except (ValueError, TypeError):
        return default


# 全局配置（load_env 之后再读）
MODEL_BASE_URL = get("MODEL_BASE_URL", "")
MODEL_API_KEY = get("MODEL_API_KEY", "")
MODEL_NAME = get("MODEL_NAME", "meta-llama/llama-3.3-70b-instruct:free")

BOX_API_BASE = get("BOX_API_BASE", "")
BOX_ACCESS_TOKEN = get("BOX_ACCESS_TOKEN", "")
BOX_FOLDER_ID = get("BOX_FOLDER_ID", "0")

GITHUB_API_BASE = get("GITHUB_API_BASE", "https://api.github.com")
GITHUB_TOKEN = get("GITHUB_TOKEN", "")
GITHUB_REPO = get("GITHUB_REPO", "")

MAKEFUN_API = get("MAKEFUN_API", "https://make.fun/api/competitions?status=open&limit=100")
MAKEFUN_TIMEOUT = get("MAKEFUN_TIMEOUT", 30, cast=int)
MAKEFUN_RETRIES = get("MAKEFUN_RETRIES", 3, cast=int)
MAKEFUN_BACKOFF = get("MAKEFUN_BACKOFF", 1, cast=int)

BRIEFING_TOP = get("BRIEFING_TOP", 10, cast=int)
BRIEFING_CATEGORY = get("BRIEFING_CATEGORY", "")

LOG_LEVEL = get("LOG_LEVEL", "INFO")
DRY_RUN = get("DRY_RUN", "false", cast=str).lower() == "true"
