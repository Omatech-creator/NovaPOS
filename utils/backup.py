"""
Backup & restore for the SQLite database.

Uses SQLite's online backup API via a simple file copy after a WAL checkpoint,
so backups are consistent even while the app is running.
"""
from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from config.settings import BACKUP_DIR, DB_PATH


def create_backup() -> Path:
    """Create a timestamped .db backup and return its path."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = BACKUP_DIR / f"pos_backup_{ts}.db"

    # Use sqlite backup API for a consistent snapshot.
    src = sqlite3.connect(str(DB_PATH))
    dst = sqlite3.connect(str(dest))
    with dst:
        src.backup(dst)
    src.close()
    dst.close()
    return dest


def list_backups() -> list[Path]:
    if not BACKUP_DIR.exists():
        return []
    return sorted(BACKUP_DIR.glob("pos_backup_*.db"), reverse=True)


def restore_backup(backup_path: str | Path) -> bool:
    """Restore the DB from a backup file. App should restart afterwards."""
    backup_path = Path(backup_path)
    if not backup_path.exists():
        return False
    # Safety copy of current db before overwriting.
    if DB_PATH.exists():
        shutil.copy2(DB_PATH, DB_PATH.with_suffix(".db.prerestore"))
    shutil.copy2(backup_path, DB_PATH)
    return True
