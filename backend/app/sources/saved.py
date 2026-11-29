"""Saved uploads: remembers uploaded files so they are registered again after a restart.

Why: sources live in memory. Only files under data/uploads/ are written down, as a name
and a path. Connection strings are never saved, so no password reaches the disk.
"""
import json
import logging
from pathlib import Path

from app.config import DATA_DIR, UPLOAD_DIR
from app.sources import registry

log = logging.getLogger(__name__)
SAVED_FILE = DATA_DIR / "sources.json"


def load():
    """[{name, path}], or nothing if the file is missing or unreadable."""
    try:
        entries = json.loads(SAVED_FILE.read_text(encoding="utf-8"))
        return [e for e in entries if isinstance(e, dict) and {"name", "path"} <= set(e)]
    except (OSError, ValueError, TypeError):
        return []


def remember(name, path):
    """Add or replace one upload. Anything outside the upload folder is ignored."""
    if not path or not Path(path).resolve().is_relative_to(UPLOAD_DIR.resolve()):
        return
    entries = [e for e in load() if registry.slug(e["name"]) != registry.slug(name)]
    entries.append({"name": name, "path": Path(path).resolve().as_posix()})
    SAVED_FILE.parent.mkdir(parents=True, exist_ok=True)
    SAVED_FILE.write_text(json.dumps(entries, indent=2), encoding="utf-8")


def register_saved():
    """Register the saved uploads. A source from .env with the same name wins."""
    for entry in load():
        if registry.slug(entry["name"]) in registry.SOURCES:
            continue
        try:
            registry.add_source(entry["path"], entry["name"])
        except Exception as error:  # a deleted file must not stop the server
            log.warning("Could not register %s: %s", entry["name"], registry.mask(error))
