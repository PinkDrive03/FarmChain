from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env", override=False)


def env_bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    environment: str = field(
        default_factory=lambda: os.getenv("FARMCHAIN_ENV", "development")
    )
    demo_mode: bool = field(
        default_factory=lambda: env_bool("FARMCHAIN_DEMO_MODE", False)
    )
    public_demo_login: bool = field(
        default_factory=lambda: env_bool("FARMCHAIN_PUBLIC_DEMO_LOGIN", False)
    )
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "FARMCHAIN_DATABASE_URL",
            f"sqlite:///{(ROOT_DIR / 'backend' / 'farmchain-local.db').as_posix()}",
        )
    )
    frontend_origin: str = field(
        default_factory=lambda: os.getenv(
            "FARMCHAIN_FRONTEND_ORIGIN", "http://localhost:3000"
        )
    )
    public_base_url: str = field(
        default_factory=lambda: os.getenv(
            "FARMCHAIN_PUBLIC_BASE_URL", "http://localhost:3000"
        )
    )
    session_cookie: str = field(
        default_factory=lambda: os.getenv(
            "FARMCHAIN_SESSION_COOKIE", "farmchain_session"
        )
    )
    session_hours: int = field(
        default_factory=lambda: int(os.getenv("FARMCHAIN_SESSION_HOURS", "12"))
    )
    password_iterations: int = field(
        default_factory=lambda: int(
            os.getenv("FARMCHAIN_PASSWORD_ITERATIONS", "600000")
        )
    )
    max_upload_mb: int = field(
        default_factory=lambda: int(os.getenv("FARMCHAIN_MAX_UPLOAD_MB", "10"))
    )
    file_storage: str = field(default_factory=lambda: os.getenv("FARMCHAIN_FILE_STORAGE", "auto").lower())
    auto_migrate: bool = field(
        default_factory=lambda: env_bool("FARMCHAIN_AUTO_MIGRATE", False)
    )
    migration_database_url: str = field(
        default_factory=lambda: os.getenv("FARMCHAIN_MIGRATION_DATABASE_URL", "")
    )
    supabase_url: str = field(
        default_factory=lambda: os.getenv("SUPABASE_URL", "").rstrip("/")
    )
    supabase_service_key: str = field(
        default_factory=lambda: os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    )
    storage_bucket: str = field(
        default_factory=lambda: os.getenv(
            "FARMCHAIN_STORAGE_BUCKET", "farmchain-private"
        )
    )
    upload_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv("FARMCHAIN_UPLOAD_DIR") or str(ROOT_DIR / "backend" / "uploads")
        )
    )
    rpc_url: str = field(
        default_factory=lambda: os.getenv("FARMCHAIN_BLOCKCHAIN_RPC_URL", "")
    )
    chain_id: int = field(
        default_factory=lambda: int(os.getenv("FARMCHAIN_CHAIN_ID", "11155111"))
    )
    contract_address: str = field(
        default_factory=lambda: os.getenv("FARMCHAIN_CONTRACT_ADDRESS", "")
    )
    private_key: str = field(
        default_factory=lambda: os.getenv("FARMCHAIN_BLOCKCHAIN_PRIVATE_KEY", "")
    )
    confirmations: int = field(
        default_factory=lambda: int(
            os.getenv("FARMCHAIN_BLOCKCHAIN_CONFIRMATIONS", "2")
        )
    )
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    gemini_model: str = field(
        default_factory=lambda: os.getenv("FARMCHAIN_GEMINI_MODEL", "")
    )
    local_ai_url: str = field(
        default_factory=lambda: os.getenv("FARMCHAIN_LOCAL_AI_URL", "")
    )
    local_ai_model: str = field(
        default_factory=lambda: os.getenv("FARMCHAIN_LOCAL_AI_MODEL", "gemma3:4b")
    )
    ai_daily_tokens: int = field(
        default_factory=lambda: int(os.getenv("FARMCHAIN_AI_DAILY_TOKENS", "20000"))
    )

    @property
    def demo_switcher_enabled(self) -> bool:
        return self.demo_mode and self.environment.lower() not in {"production", "prod"}

    @property
    def demo_login_enabled(self) -> bool:
        return self.demo_switcher_enabled or (self.demo_mode and self.public_demo_login)

    @property
    def allowed_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.frontend_origin.split(",")
            if origin.strip()
        ]


settings = Settings()
