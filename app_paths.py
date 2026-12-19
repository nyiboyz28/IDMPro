"""Where the desktop app keeps its data, and its small config file.

Installed apps must not write into Program Files, so everything that
changes at runtime (Telegram session, RedNote cookies, jobs, settings,
downloads) lives in the per-user app-data folder:

    Windows:  %APPDATA%\\IDMPro
    macOS:    ~/Library/Application Support/IDMPro
    Linux:    ~/.local/share/IDMPro

Set IDMPRO_DATA_DIR to override (used by tests).
"""

import hashlib
import hmac
import json
import os
import secrets
import sys

APP_NAME = "IDMPro"
CONFIG_FILE = "app_config.json"


def resource_dir():
    """Folder holding bundled read-only files (static/, vendor/)."""
    if getattr(sys, "frozen", False):
        # PyInstaller: data files sit next to the exe (onedir) or in
        # the _MEIPASS temp folder (onefile).
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def data_dir():
    override = os.environ.get("IDMPRO_DATA_DIR")
    if override:
        path = override
    elif sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        path = os.path.join(base, APP_NAME)
    elif sys.platform == "darwin":
        path = os.path.expanduser(
            os.path.join("~/Library/Application Support", APP_NAME))
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser(
            "~/.local/share")
        path = os.path.join(base, APP_NAME)
    os.makedirs(path, exist_ok=True)
    os.makedirs(os.path.join(path, "downloads"), exist_ok=True)
    return path


def vendor_dir():
    """Bundled aria2c.exe / ffmpeg.exe live here in the installer."""
    return os.path.join(resource_dir(), "vendor")


def load_config():
    path = os.path.join(data_dir(), CONFIG_FILE)
    try:
        with open(path, "r", encoding="utf-8") as f:
            config = json.load(f)
        if isinstance(config, dict):
            return config
    except Exception:
        pass
    return {}


def save_config(config):
    path = os.path.join(data_dir(), CONFIG_FILE)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
    os.replace(tmp, path)


def set_server_password(config, password):
    """Store only a salted hash of the server-mode dashboard password."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), 200_000)
    config["server_password"] = {"salt": salt, "hash": digest.hex()}
    return config


def check_server_password(config, password):
    stored = config.get("server_password") or {}
    salt, expected = stored.get("salt"), stored.get("hash")
    if not salt or not expected or password is None:
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), 200_000)
    return hmac.compare_digest(digest.hex(), expected)


def has_server_password(config):
    stored = config.get("server_password") or {}
    return bool(stored.get("salt") and stored.get("hash"))
