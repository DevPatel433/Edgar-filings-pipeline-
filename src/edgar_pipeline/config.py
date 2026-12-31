import os
from dataclasses import dataclass, field


def _csv(name: str, default: str) -> tuple:
    return tuple(x.strip().upper() for x in os.getenv(name, default).split(",") if x.strip())


@dataclass(frozen=True)
class Settings:
    # SEC requires a descriptive User-Agent with contact info.
    user_agent: str = os.getenv("SEC_USER_AGENT", "EdgarPipeline dev@example.com")
    # Stay below SEC's fair-access limit of 10 requests/second.
    sec_rps: float = float(os.getenv("SEC_RPS", "8"))
    forms: tuple = field(default_factory=lambda: _csv("EDGAR_FORMS", "10-K,10-Q,8-K"))
    watchlist: tuple = field(default_factory=lambda: _csv("WATCHLIST", "AAPL,MSFT,NVDA,JPM,XOM"))
    raw_dir: str = os.getenv("RAW_DIR", "data/raw")
    db_path: str = os.getenv("DB_PATH", "data/index.db")
    embed_model: str = os.getenv("EMBED_MODEL", "hashing")  # "hashing" or a sentence-transformers model name
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "300"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "50"))


settings = Settings()
