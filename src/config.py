"""Configuration loader with .env + optional SQLite runtime overrides."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_env() -> None:
    if load_dotenv is not None:
        env_file = PROJECT_ROOT / ".env"
        if env_file.exists():
            load_dotenv(env_file, override=False)


load_env()


@dataclass
class AppConfig:
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8080"))
    db_path: str = os.getenv("DB_PATH", str(PROJECT_ROOT / "data" / "hunter.db"))
    ai_api_base: str = os.getenv("AI_API_BASE", "https://api.netraruntime.com/v1")
    ai_api_key: str = os.getenv("AI_API_KEY", "") or os.getenv("NETRA_API_KEY", "")
    ai_model: str = os.getenv("AI_MODEL", "deepseek/deepseek-v4.1-flash:uncensored")
    ai_concurrency: int = int(os.getenv("AI_CONCURRENCY", "1"))
    ai_limit: int = int(os.getenv("AI_LIMIT", "8"))
    ai_timeout: float = float(os.getenv("AI_TIMEOUT", "120"))
    urlscan_api_key: str = os.getenv("URLSCAN_API_KEY", "")
    verify_concurrency: int = int(os.getenv("VERIFY_CONCURRENCY", "25"))
    verify_timeout: int = int(os.getenv("VERIFY_TIMEOUT", "12"))
    auto_approve_heuristic_score: int = int(os.getenv("AUTO_APPROVE_HEURISTIC_SCORE", "82"))
    max_pivot_depth: int = int(os.getenv("MAX_PIVOT_DEPTH", "2"))

    def ensure_dirs(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)


DEFAULT_CONFIG = AppConfig()
