# Shared settings: loads backend/.env so every script reads secrets the same way.
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_DIR.parent / "data"
MODELS_DIR = BACKEND_DIR / "models"

load_dotenv(BACKEND_DIR / ".env")


def setting(name):
    """Return one value from .env, or stop with a clear message."""
    value = os.getenv(name)
    if not value:
        raise SystemExit(f"{name} is missing. Add it to backend/.env")
    return value
