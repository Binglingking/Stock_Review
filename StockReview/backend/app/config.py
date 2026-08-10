import os
from functools import lru_cache


class Settings:
    def __init__(self):
        self.database_url = os.getenv("DATABASE_URL", "sqlite:///./data/stockreview.db")
        self.sync_hour = int(os.getenv("SYNC_HOUR", "15"))
        self.sync_minute = int(os.getenv("SYNC_MINUTE", "30"))
        self.default_fee_rate = float(os.getenv("DEFAULT_FEE_RATE", "0.0003"))
        self.cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173")


@lru_cache
def get_settings() -> Settings:
    return Settings()
