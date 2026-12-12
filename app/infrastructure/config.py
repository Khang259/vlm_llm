import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    database_url: str
    ydc_api_key: str
    user_id: str
    history_size: int


def load_settings() -> Settings:
    load_dotenv()
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Thiếu DATABASE_URL trong .env")
    return Settings(
        database_url=database_url,
        ydc_api_key=os.getenv("YDC_API_KEY", ""),
        user_id=os.getenv("CHAT_USER_ID", "local"),
        history_size=int(os.getenv("CHAT_HISTORY_SIZE", "10")),
    )
