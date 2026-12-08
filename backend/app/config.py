import os

DATABASE_URL: str = os.environ.get("DATABASE_URL", "sqlite:///./caffeine.db")
COOKIE_SECURE: bool = os.environ.get("COOKIE_SECURE", "false").strip().lower() in (
    "1",
    "true",
    "yes",
    "on",
)
