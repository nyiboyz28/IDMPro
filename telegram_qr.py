"""Telegram QR login, like Telegram Web / Desktop.

Flow: the app shows a QR code, you scan it in the Telegram phone app
(Settings -> Devices -> Link Desktop Device), and this session becomes
logged in. No phone number or OTP code is typed into the app. If the
account has a 2FA cloud password, Telegram asks for it after the scan.

Note: Telegram still requires an api_id/api_hash pair for any
third-party client (from https://my.telegram.org/apps). The QR code
replaces the phone/OTP step, not the api keys. They are asked once,
on first Telegram login, and stored in tg_config.json in the app-data
folder. Never bundle your own api_hash into an installer you share.
"""

import asyncio
import datetime
import io
import json
import os
import shutil

import app_paths

from telethon import TelegramClient, errors

CONFIG_FILE = "tg_config.json"
SESSION_NAME = "telegram_session"


def _read_credentials_file(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            config = json.load(f)
        api_id = int(config["api_id"])
        api_hash = str(config["api_hash"]).strip()
        if api_id > 0 and api_hash and "YOUR_" not in api_hash:
            return api_id, api_hash
    except Exception:
        pass
    return None


def load_api_credentials(data_path):
    """Saved credentials first; then an optional private-build file.

    private_api.json is only bundled when the builder deliberately
    creates it for a PERSONAL installer (see README-APP.txt). It must
    never be in an installer shared with other people: anyone could
    extract the api_hash, and abuse would get the app credentials
    banned for everyone using that build.
    """
    credentials = _read_credentials_file(
        os.path.join(data_path, CONFIG_FILE))
    if credentials:
        return credentials
    return _read_credentials_file(
        os.path.join(app_paths.resource_dir(), "private_api.json"))


def import_existing_login(data_path, source_dir):
    """Copy tg_config.json (+ session) from the old Downloader folder.

    Returns (credentials, session_imported). With the session copied,
    the app is already logged in and no QR scan is needed either.
    Raises ValueError if the folder has no usable tg_config.json.
    """
    credentials = _read_credentials_file(
        os.path.join(source_dir, CONFIG_FILE))
    if not credentials:
        raise ValueError(
            "No usable tg_config.json in that folder. Choose your old "
            "Downloader folder (the one containing tg_config.json and "
            "telegram_session.session).")
    os.makedirs(data_path, exist_ok=True)
    shutil.copy2(os.path.join(source_dir, CONFIG_FILE),
                 os.path.join(data_path, CONFIG_FILE))
    session_imported = False
    for name in (SESSION_NAME + ".session", SESSION_NAME + ".session-journal"):
        source = os.path.join(source_dir, name)
        if os.path.exists(source):
            shutil.copy2(source, os.path.join(data_path, name))
            session_imported = True
    return credentials, session_imported


def save_api_credentials(data_path, api_id, api_hash):
    path = os.path.join(data_path, CONFIG_FILE)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"api_id": int(api_id), "api_hash": str(api_hash)}, f)


def qr_png_bytes(url, box_size=10):
    """Render a QR code URL to PNG bytes for display in the app."""
    import qrcode

    img = qrcode.make(url, box_size=box_size, border=2)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


async def qr_login(data_path, api_id, api_hash,
                   on_qr, on_status, ask_password, is_cancelled,
                   client_factory=None):
    """Run QR login until success, cancel, or error.

    on_qr(url):            show this URL as a QR code (refreshes itself)
    on_status(text):       progress text for the dialog
    ask_password():        return the 2FA password, or None to cancel.
                           May be a plain function or a coroutine.
    is_cancelled():        True when the user closed the dialog
    Returns the logged-in user's display name.
    """
    factory = client_factory or (
        lambda: TelegramClient(
            os.path.join(data_path, SESSION_NAME), api_id, api_hash))
    client = factory()
    await client.connect()
    try:
        if await client.is_user_authorized():
            me = await client.get_me()
            on_status("Already logged in to Telegram.")
            return _display_name(me)

        on_status("Scan this QR code in Telegram on your phone:\n"
                  "Settings -> Devices -> Link Desktop Device")
        qr = await client.qr_login()
        on_qr(qr.url)
        while True:
            if is_cancelled():
                raise asyncio.CancelledError()
            try:
                # QR tokens expire in about 30 seconds; wait in short
                # slices so Cancel stays responsive, then recreate.
                await qr.wait(timeout=5)
                break
            except asyncio.TimeoutError:
                if is_cancelled():
                    raise asyncio.CancelledError()
                # Only replace the code when its token really expired
                # (about 30s); changing it every few seconds would
                # make scanning a race.
                expires = getattr(qr, "expires", None)
                now = datetime.datetime.now(datetime.timezone.utc)
                if expires is not None:
                    if expires.tzinfo is None:
                        expires = expires.replace(
                            tzinfo=datetime.timezone.utc)
                    if now < expires - datetime.timedelta(seconds=2):
                        continue
                try:
                    await qr.recreate()
                except Exception:
                    qr = await client.qr_login()
                on_qr(qr.url)
            except errors.SessionPasswordNeededError:
                on_status("QR accepted. Enter your Telegram "
                          "two-step verification password.")
                password = ask_password()
                if asyncio.iscoroutine(password):
                    password = await password
                if not password:
                    raise asyncio.CancelledError()
                await client.sign_in(password=password)
                break

        me = await client.get_me()
        on_status("Telegram login successful.")
        return _display_name(me)
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass


def _display_name(me):
    if me is None:
        return "Telegram user"
    name = " ".join(part for part in
                    [getattr(me, "first_name", None),
                     getattr(me, "last_name", None)] if part)
    username = getattr(me, "username", None)
    if name and username:
        return f"{name} (@{username})"
    return name or (f"@{username}" if username else "Telegram user")
