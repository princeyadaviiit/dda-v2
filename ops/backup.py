"""SQLite WAL checkpoint and timestamped backup tool."""
from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

from backend.config import get_settings
from backend.database import Database


def create_backup() -> Path:
    settings = get_settings()
    db_path = settings.db_path
    if not db_path.exists():
        raise FileNotFoundError(f"Database not found at {db_path}")

    db = Database(db_path)
    db.checkpoint()
    db.close()

    backup_dir = settings.project_root / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = backup_dir / f"dda_agent_backup_{ts}.db"
    shutil.copy2(db_path, dest)
    return dest


if __name__ == "__main__":
    out = create_backup()
    print(f"Backup created: {out}")
