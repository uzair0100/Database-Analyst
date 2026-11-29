"""Settings for the app: folder paths, limits and backend/.env.

Why: every module reads paths and secrets from one place.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_DIR.parent / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
CACHE_DIR = DATA_DIR / "cache"
MAX_ROWS = 1000
TIMEOUT_SECONDS = 10

load_dotenv(BACKEND_DIR / ".env")


def setting(name, default=None):
    """One value from the environment, or the default."""
    return os.getenv(name) or default
