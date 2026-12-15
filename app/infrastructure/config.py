import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from app.infrastructure.ops.chaos import ChaosConfig
from app.infrastructure.ops.feature_flags import FeatureFlags

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PDF = ROOT / "Patterns of Enterprise Application Architecture.pdf"


def _flag(name: str, default: str = "true") -> bool:
    return os.getenv(name, default).lower() in {"1", "true", "yes"}


@dataclass(frozen=True)
class Settings:
    database_url: str
    ydc_api_key: str
    user_id: str
    acl_owner: str
    history_size: int
    token_budget: int
    summary_ratio: float
    summary_target_ratio: float
    keep_recent: int
    summary_max_tokens: int
    rag_pdf_path: str
    support_channel: str
    model_timeout_sec: float
    model_max_retries: int
    model_backoff_base: float
    fallback_enabled: bool
    tool_max_steps: int
    tool_timeout_sec: float
    user_timezone: str
    write_undo_hours: int
    feature_flags: FeatureFlags
    canary_percent: int
    circuit_failure_threshold: int
    circuit_open_seconds: float
    chaos: ChaosConfig
    log_retention_days: int


def load_settings() -> Settings:
    env_path = ROOT / ".env"
    load_dotenv(env_path, override=True)
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError(f"Thiếu DATABASE_URL trong {env_path} (không đọc .env.example)")
    return Settings(
        database_url=database_url,
        ydc_api_key=os.getenv("YDC_API_KEY", ""),
        user_id=os.getenv("CHAT_USER_ID", "local"),
        acl_owner=os.getenv("CHAT_ACL_OWNER", "local"),
        history_size=int(os.getenv("CHAT_HISTORY_SIZE", "10")),
        token_budget=int(os.getenv("CHAT_TOKEN_BUDGET", "0")),
        summary_ratio=float(os.getenv("CHAT_SUMMARY_RATIO", "0.8")),
        summary_target_ratio=float(os.getenv("CHAT_SUMMARY_TARGET_RATIO", "0.4")),
        keep_recent=int(os.getenv("CHAT_KEEP_RECENT", "4")),
        summary_max_tokens=int(os.getenv("CHAT_SUMMARY_MAX_TOKENS", "256")),
        rag_pdf_path=os.getenv("RAG_PDF_PATH", str(DEFAULT_PDF)),
        support_channel=os.getenv(
            "SUPPORT_CHANNEL", "email hỗ trợ: support@example.com"
        ),
        model_timeout_sec=float(os.getenv("MODEL_TIMEOUT_SEC", "120")),
        model_max_retries=int(os.getenv("MODEL_MAX_RETRIES", "3")),
        model_backoff_base=float(os.getenv("MODEL_BACKOFF_BASE", "1.0")),
        fallback_enabled=_flag("FALLBACK_ENABLED", "true"),
        tool_max_steps=int(os.getenv("TOOL_MAX_STEPS", "5")),
        tool_timeout_sec=float(os.getenv("TOOL_TIMEOUT_SEC", "20")),
        user_timezone=os.getenv("USER_TIMEZONE", "Asia/Ho_Chi_Minh"),
        write_undo_hours=int(os.getenv("WRITE_UNDO_HOURS", "24")),
        feature_flags=FeatureFlags(
            rag=_flag("FF_RAG", "true"),
            read_tools=_flag("FF_READ_TOOLS", "true"),
            write_tools=_flag("FF_WRITE_TOOLS", "true"),
            tool_list_documents=_flag("FF_TOOL_LIST_DOCUMENTS", "true"),
            tool_search_documents_keyword=_flag(
                "FF_TOOL_SEARCH_DOCUMENTS_KEYWORD", "true"
            ),
            tool_get_document_pages=_flag("FF_TOOL_GET_DOCUMENT_PAGES", "true"),
            write_create_reminder=_flag("FF_WRITE_CREATE_REMINDER", "true"),
            write_delete_reminder=_flag("FF_WRITE_DELETE_REMINDER", "true"),
            write_undo=_flag("FF_WRITE_UNDO", "true"),
        ),
        canary_percent=int(os.getenv("CANARY_PERCENT", "100")),
        circuit_failure_threshold=int(os.getenv("CIRCUIT_FAILURE_THRESHOLD", "3")),
        circuit_open_seconds=float(os.getenv("CIRCUIT_OPEN_SECONDS", "30")),
        chaos=ChaosConfig(
            model_timeout=_flag("CHAOS_MODEL_TIMEOUT", "false"),
            tool_error=os.getenv("CHAOS_TOOL_ERROR", "").strip(),
            rate_limit=_flag("CHAOS_RATE_LIMIT", "false"),
        ),
        log_retention_days=int(os.getenv("LOG_RETENTION_DAYS", "30")),
    )
