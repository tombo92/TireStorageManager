#!/usr/bin/env python
# @Date    : 2026-02-03 06:54:54
# @Author  : Tom Brandherm (https://github.com/tombo92)
# @Link    : https://github.com/tombo92/TireStorageManager
"""
App Configurations

Paths can be overridden via environment variables so that the
PyInstaller EXE + Windows Service can use a separate data directory:
  TSM_DATA_DIR  →  base for db/ and backups/

Note: touched to trigger a release build after the installer crash fix
(invalid Tkinter colour) — see CHANGELOG.md [Unreleased].
"""
# ========================================================
# IMPORTS
# ========================================================
import os
import secrets
import sys
from pathlib import Path

# ========================================================
# GLOBALS
# ========================================================
VERSION = "1.17.0"
APP_NAME = os.environ.get("TSM_APP_NAME", "Reifenmanager")

# Set to "1" by the CI on develop builds — signals a pre-release/test build
IS_PRERELEASE: bool = os.environ.get("TSM_PRERELEASE", "0") == "1"

BASE_DIR = Path(__file__).resolve().parent

# Data directory: default = repo root, override with TSM_DATA_DIR.
# A packaged program unpacks to a temporary folder that is deleted on exit, so
# it must never keep its data next to its code. Installed services always set
# the directory themselves.
def default_data_dir(base_dir: Path) -> Path:
    if not getattr(sys, "frozen", False):
        return base_dir
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local) / "TireStorageManager"
    return Path.home() / ".local" / "share" / "tirestoragemanager"


_DEFAULT_DATA_DIR = default_data_dir(BASE_DIR)
DATA_DIR = Path(os.environ.get("TSM_DATA_DIR", str(_DEFAULT_DATA_DIR)))

DB_DIR = DATA_DIR / "db"
DB_PATH = str(DB_DIR / "wheel_storage.db")
BACKUP_DIR = str(DATA_DIR / "backups")
LOG_DIR = str(DATA_DIR / "logs")
LOG_LEVEL = os.getenv("TSM_LOG_LEVEL", "INFO").upper()

os.makedirs(str(DB_DIR), exist_ok=True)
os.makedirs(BACKUP_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)



def load_secret_key(data_dir: Path) -> str:
    """Return the session key: TSM_SECRET_KEY, or a random one per installation.

    The random key is stored in the data directory, so sessions survive a
    restart. The old public default counts as "not set": anyone could read it
    in this repository and forge sessions and CSRF tokens with it.
    """
    from_env = os.environ.get("TSM_SECRET_KEY", "").strip()
    if from_env and from_env != "change-me-please":
        return from_env
    key_file = data_dir / "secret.key"
    try:
        # "x" fails if the file exists, so an existing key is never replaced.
        with open(key_file, "x", encoding="ascii",
                  opener=lambda path, flags: os.open(path, flags, 0o600)) as fh:
            fh.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    key = key_file.read_text(encoding="ascii").strip()
    if not key:
        raise RuntimeError(f"{key_file} is empty. Delete it to create a new key.")
    return key


SECRET_KEY = load_secret_key(DATA_DIR)
HOST = "0.0.0.0"  # noqa: S104 - LAN access on purpose, see README
PORT = 5000
