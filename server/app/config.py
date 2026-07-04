"""应用配置 — 从 .env 文件加载，未设置的变量使用默认值。"""

import os
from pathlib import Path

from dotenv import load_dotenv

# 加载 server/.env（向上从 app/ 目录找）
_env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_env_path)

# ── 读取配置 ──────────────────────────────────────────────
SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
DB_URL: str = os.getenv("DB_URL", "sqlite:///./auth_unify.db")
CORS_ORIGINS: list[str] = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
ADMIN_DEFAULT_PASSWORD: str = os.getenv("ADMIN_DEFAULT_PASSWORD", "__UNSET__")
TOKEN_EXPIRE_HOURS: int = int(os.getenv("TOKEN_EXPIRE_HOURS", "8"))
BCRYPT_ROUNDS: int = 12
PASSWORD_MIN_LENGTH: int = 6
RATE_LIMIT: str = os.getenv("RATE_LIMIT", "5/minute")
