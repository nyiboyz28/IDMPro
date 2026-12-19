"""Core tests that do not need a GUI or a real Telegram/RedNote account.

Run:  python test_core.py
"""
import asyncio
import datetime
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["IDMPRO_DATA_DIR"] = tempfile.mkdtemp(prefix="idmpro-test-")
os.environ["IDMPRO_MODE"] = "server"

import app_paths
import cookie_export
import public_telegram
import telegram_qr
from telethon import errors


def test_password_and_config():
    config = {}
    assert not app_paths.has_server_password(config)
    app_paths.set_server_password(config, "correct horse")
    assert app_paths.has_server_password(config)
    assert app_paths.check_server_password(config, "correct horse")
    assert not app_paths.check_server_password(config, "wrong")
    assert "correct horse" not in str(config), "password stored in plain text!"
    print("1) server password: hashed, correct accepted, wrong rejected")


def test_cookie_export():
    cookies = [
        {"name": "web_session", "value": "abc", "domain": ".xiaohongshu.com",
         "path": "/", "expires": 1893456000, "secure": True, "http_only": True},
        {"name": "a1", "value": "xyz", "domain": ".xiaohongshu.com",
         "path": "/", "expires": 0, "secure": True, "http_only": False},
        {"name": "tracker", "value": "no", "domain": ".example.com",
         "path": "/", "expires": 0, "secure": False, "http_only": False},
    ]
    text, names = cookie_export.cookies_to_netscape(cookies)
    assert names == ["web_session", "a1"], names
    assert "#HttpOnly_.xiaohongshu.com\tTRUE\t/\tTRUE\t1893456000\tweb_session\tabc" in text
    assert "example.com" not in text
    path = os.path.join(app_paths.data_dir(), "cookies.txt")
    ok, msg = cookie_export.save_rednote_cookies(cookies, path)
    assert ok and os.path.exists(path)
    ok, _ = cookie_export.save_rednote_cookies([], path)
    assert not ok
    print("2) RedNote cookies: Netscape format, login cookie kept, "
          "other sites dropped")


class FakeQr:
    def __init__(self, client):
        self.client = client
        self.url = "tg://login?token=fake1"
        self.expires = (datetime.datetime.now(datetime.timezone.utc)
                        - datetime.timedelta(seconds=1))  # already expired

    async def recreate(self):
        self.url = "tg://login?token=fake2"
        self.expires = (datetime.datetime.now(datetime.timezone.utc)
                        + datetime.timedelta(seconds=30))

    async def wait(self, timeout=None):
        self.client.waits += 1
        if self.client.waits == 1:
            raise asyncio.TimeoutError()          # expired -> recreate
        raise errors.SessionPasswordNeededError(request=None)  # then 2FA


class FakeClient:
    def __init__(self):
        self.waits = 0
        self.signed_in_with = None
        self.disconnected = False

    async def connect(self):
        pass

    async def is_user_authorized(self):
        return False

    async def qr_login(self):
        return FakeQr(self)

    async def sign_in(self, password=None):
        self.signed_in_with = password

    async def get_me(self):
        class Me:
            first_name = "Henry"
            last_name = None
            username = "henry"
        return Me()

    async def disconnect(self):
        self.disconnected = True


def test_qr_login_flow():
    shown_qrs, statuses = [], []
    fake = FakeClient()
    name = asyncio.run(telegram_qr.qr_login(
        app_paths.data_dir(), 12345, "hash",
        on_qr=shown_qrs.append,
        on_status=statuses.append,
        ask_password=lambda: "my-2fa-password",
        is_cancelled=lambda: False,
        client_factory=lambda: fake,
    ))
    assert name == "Henry (@henry)", name
    assert shown_qrs == ["tg://login?token=fake1",
                         "tg://login?token=fake2"], shown_qrs
    assert fake.signed_in_with == "my-2fa-password"
    assert fake.disconnected
    png = telegram_qr.qr_png_bytes("tg://login?token=fake")
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    print("3) Telegram QR: code shown, expired code refreshed, "
          "2FA password accepted, QR PNG renders")


def test_flask_local_vs_server():
    config = app_paths.load_config()
    app_paths.set_server_password(config, "lan-password-123")
    app_paths.save_config(config)

    import app as dashboard
    client = dashboard.app.test_client()

    # This PC (app window): no login needed even in server mode.
    assert client.get("/api/status").status_code == 200
    status = client.get("/api/telegram_status").get_json()
    assert status["public_without_login"] is True

    # Another device on the LAN: must log in first.
    lan = {"REMOTE_ADDR": "192.168.1.50"}
    assert client.get("/api/status", environ_base=lan).status_code == 401
    bad = client.post("/login", data={"password": "wrong"},
                      environ_base=lan)
    assert b"Invalid Password" in bad.data
    good = client.post("/login", data={"password": "lan-password-123"},
                       environ_base=lan)
    assert good.status_code in (301, 302)
    assert client.get("/api/status", environ_base=lan).status_code == 200
    print("4) Local vs Server: this PC trusted, LAN device must log in "
          "with the set password")


def test_bundled_vendor_tools():
    vendor = tempfile.mkdtemp()
    for name in ("aria2c.exe", "ffmpeg.exe"):
        open(os.path.join(vendor, name), "wb").write(b"fake")
    original = app_paths.vendor_dir
    app_paths.vendor_dir = lambda: vendor
    try:
        import movie_link_downloader as mld
        opts = mld.build_opts("https://example.com/v.mp4", "best",
                              lambda d: None, lambda m: None,
                              lambda d: None)
        assert opts["external_downloader"].endswith("aria2c.exe")
        assert opts["ffmpeg_location"].endswith("ffmpeg.exe")
        assert opts["concurrent_fragment_downloads"] == 16
    finally:
        app_paths.vendor_dir = original
    print("5) Bundled aria2/ffmpeg inside the installer are used")


def test_import_old_login_and_private_build():
    import json as _json
    old_dir = tempfile.mkdtemp()
    with open(os.path.join(old_dir, "tg_config.json"), "w") as f:
        _json.dump({"api_id": 777, "api_hash": "abc123"}, f)
    open(os.path.join(old_dir, "telegram_session.session"), "wb").write(b"s")
    data = tempfile.mkdtemp()
    credentials, session_imported = telegram_qr.import_existing_login(data, old_dir)
    assert credentials == (777, "abc123") and session_imported
    assert os.path.exists(os.path.join(data, "telegram_session.session"))
    assert telegram_qr.load_api_credentials(data) == (777, "abc123")
    try:
        telegram_qr.import_existing_login(data, tempfile.mkdtemp())
        raise AssertionError("empty folder should fail")
    except ValueError:
        pass
    # Private-build fallback: private_api.json in the resource folder.
    resource = tempfile.mkdtemp()
    with open(os.path.join(resource, "private_api.json"), "w") as f:
        _json.dump({"api_id": 888, "api_hash": "def456"}, f)
    original = app_paths.resource_dir
    app_paths.resource_dir = lambda: resource
    try:
        assert telegram_qr.load_api_credentials(tempfile.mkdtemp()) == (888, "def456")
    finally:
        app_paths.resource_dir = original
    print("6) Import old Downloader login + private-build api fallback")


def test_public_telegram_no_login():
    # Link parsing: public yes, private no.
    assert public_telegram.parse_public_link("https://t.me/mychannel/123") == ("mychannel", 123)
    assert public_telegram.parse_public_link("https://t.me/s/mychannel/123") == ("mychannel", 123)
    assert public_telegram.parse_public_link("https://t.me/mychannel/45/123") == ("mychannel", 123)
    assert public_telegram.parse_public_link("https://t.me/c/1234567/89") is None
    # Embed page parsing.
    page = '<video src="https://cdn.example.com/v.mp4?token=a&amp;b"></video>'
    assert public_telegram.extract_video_url(page) == "https://cdn.example.com/v.mp4?token=a&b"
    assert public_telegram.extract_video_url("<html>no video</html>") is None

    # Parallel range download against a local server (no login anywhere).
    import hashlib, http.server, re as _re, threading
    data = os.urandom(5 * 1024 * 1024 + 999)
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_GET(self):
            range_header = self.headers.get("Range", "")
            m = _re.match(r"bytes=(\d+)-(\d+)", range_header)
            if m:
                start, end = int(m.group(1)), min(int(m.group(2)), len(data) - 1)
                body = data[start:end + 1]
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/v.mp4"
        final = os.path.join(tempfile.mkdtemp(), "downloads", "pub.mp4")
        progress = []
        public_telegram.download_http_file(
            url, final, resume_key="test", progress_hook=progress.append,
            log_hook=lambda m: None, cancel_check=lambda: False)
        assert hashlib.sha256(open(final, "rb").read()).digest() == hashlib.sha256(data).digest()
        assert progress[-1]["_percent_str"] == "100.0%"
    finally:
        server.shutdown()
    print("7) Public Telegram: link/parse OK, parallel no-login download hash OK")


def test_server_mode_setup_page():
    import time as _time
    import app as dashboard

    lan = {"REMOTE_ADDR": "192.168.1.60"}
    anon = dashboard.app.test_client()
    # LAN device must log in before the setup page/endpoints.
    assert anon.get("/telegram-setup", environ_base=lan).status_code in (301, 302)
    assert anon.post("/api/telegram_setup/start", json={},
                     environ_base=lan).status_code == 401
    # Login page itself carries the compact guide.
    login_page = anon.get("/login", environ_base=lan).data.decode()
    assert "How to get api_id / api_hash" in login_page
    assert "Public Telegram videos need no Telegram login" in login_page
    assert "IDM Pro by Nyiboyz" in login_page
    assert "non-commercial use only" in login_page

    client = dashboard.app.test_client()
    client.post("/login", data={"password": "lan-password-123"},
                environ_base=lan)
    page = client.get("/telegram-setup", environ_base=lan)
    assert page.status_code == 200
    text = page.data.decode()
    for marker in ("How to get api_id / api_hash", "API development tools",
                   "Link Desktop Device", "Setup later",
                   "Public Telegram videos need no setup"):
        assert marker in text, marker
    assert "IDM Pro by Nyiboyz" in text
    license_text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "LICENSE.txt")).read()
    assert "by Nyiboyz" in license_text
    assert "NON-COMMERCIAL" in license_text

    async def fake_qr_login(data_path, api_id, api_hash, on_qr, on_status,
                            ask_password, is_cancelled):
        assert api_id == 12345678
        on_status("Scan this QR code")
        on_qr("tg://login?token=webtest")
        password = ask_password()
        assert password == "web-2fa"
        return "Henry (@henry)"

    original = dashboard.telegram_qr.qr_login
    dashboard.telegram_qr.qr_login = fake_qr_login
    try:
        res = client.post("/api/telegram_setup/start",
                          json={"api_id": "12345678",
                                "api_hash": "a" * 32},
                          environ_base=lan)
        assert res.status_code == 200, res.data
        deadline = _time.time() + 10
        status = {}
        while _time.time() < deadline:
            status = client.get("/api/telegram_setup/status",
                                environ_base=lan).get_json()
            if status["need_password"]:
                break
            _time.sleep(0.05)
        assert status["need_password"], status
        assert status["qr_png_base64"], "QR image not sent to page"
        client.post("/api/telegram_setup/password",
                    json={"password": "web-2fa"}, environ_base=lan)
        while _time.time() < deadline:
            status = client.get("/api/telegram_setup/status",
                                environ_base=lan).get_json()
            if status["done"]:
                break
            _time.sleep(0.05)
        assert status["done"] and status["name"] == "Henry (@henry)", status
    finally:
        dashboard.telegram_qr.qr_login = original
    print("8) Server-mode page: guide on login + setup page, LAN login "
          "required, web QR + 2FA flow OK, by Nyiboyz credit present")


def test_new_ui_and_functions():
    import app as dashboard
    import movie_link_downloader

    # Download options reach yt-dlp correctly.
    opts = movie_link_downloader.build_opts(
        "https://example.com/v", "720p", lambda d: None,
        lambda m: None, lambda d: None,
        {"subtitles": True, "playlist": True, "speed_limit_kbps": 1024})
    assert "height<=720" in opts["format"]
    assert opts["writesubtitles"] and opts["noplaylist"] is False
    assert opts["ratelimit"] == 1024 * 1024
    mp3 = movie_link_downloader.build_opts(
        "https://example.com/v", "audio_mp3", lambda d: None,
        lambda m: None, lambda d: None, {})
    assert mp3["postprocessors"][0]["preferredcodec"] == "mp3"

    client = dashboard.app.test_client()
    # Settings save + read back.
    res = client.post("/api/settings", json={
        "max_concurrent": 2, "speed_limit_kbps": 2048,
        "quality": "720p", "subtitles": True})
    assert res.status_code == 200
    settings = client.get("/api/settings").get_json()["settings"]
    assert settings["max_concurrent"] == 2
    assert settings["speed_limit_kbps"] == 2048
    client.post("/api/settings", json={
        "max_concurrent": 3, "speed_limit_kbps": 0,
        "quality": "best", "subtitles": False})

    # Analyze: Telegram note + mocked site preview.
    info = client.post("/api/analyze", json={
        "url": "https://t.me/mychannel/123"}).get_json()
    assert "without login" in info["note"]
    original = movie_link_downloader.analyze_url
    movie_link_downloader.analyze_url = lambda url: {
        "title": "Demo", "thumbnail": None, "duration": 65,
        "uploader": "Nyiboyz", "extractor": "test", "heights": [1080, 720],
        "playlist_count": None}
    try:
        info = client.post("/api/analyze", json={
            "url": "https://example.com/watch"}).get_json()
        assert info["title"] == "Demo" and info["heights"] == [1080, 720]
    finally:
        movie_link_downloader.analyze_url = original

    # Stats + file metadata + retry/clear.
    status = client.get("/api/status").get_json()
    assert "stats" in status and "total_bytes" in status["stats"]
    dashboard.jobs["test-error-job"] = {
        "url": "https://example.com/x", "quality": "best",
        "status": "error", "title": "Broken", "percent": "0%",
        "speed": "N/A", "eta": "N/A", "logs": [], "cancel": False,
        "source": "Direct link", "created": 1}
    removed = client.post("/api/clear_finished").get_json()["removed"]
    assert removed >= 1 and "test-error-job" not in dashboard.jobs

    # New UI: self-contained (no CDN), responsive nav, by Nyiboyz.
    here = os.path.dirname(os.path.abspath(__file__))
    index = open(os.path.join(here, "static", "index.html")).read()
    css = open(os.path.join(here, "static", "style.css")).read()
    js = open(os.path.join(here, "static", "script.js")).read()
    assert "cdn.tailwindcss" not in index and "cdnjs" not in index
    for marker in ("bottom-nav", "sidebar", "analyze-card",
                   "library-search", "set-max-concurrent",
                   "IDM Pro by Nyiboyz", "manifest.webmanifest"):
        assert marker in index, marker
    assert "@media (max-width:820px)" in css
    assert "safe-area-inset-bottom" in css
    assert "pasteFromClipboard" in js and "renderJobs" in js

    # GitHub auto-release workflow + platform honesty doc.
    workflow = open(os.path.join(
        here, ".github", "workflows", "release.yml")).read()
    for marker in ("windows-latest", "macos-latest", "ubuntu-22.04",
                   "workflow_dispatch", "softprops/action-gh-release",
                   "private_api.json"):
        assert marker in workflow, marker
    platforms = open(os.path.join(here, "PLATFORMS.md")).read()
    assert "Add to Home Screen" in platforms
    # Auto-release on any main change + Android/iOS companion builds.
    for marker in ("branches: [main]", "PATCH + 1", "assembleRelease",
                   "xcodebuild", "IDMPro-by-Nyiboyz-Android.apk"):
        assert marker in workflow, marker
    android_main = open(os.path.join(
        here, "android/app/src/main/java/com/nyiboyz/idmpro",
        "MainActivity.kt")).read()
    assert "IntentIntegrator" in android_main
    assert "ACTION_SEND" in android_main
    ios_main = open(os.path.join(
        here, "ios/IDMPro/IDMProApp.swift")).read()
    assert "WKWebView" in ios_main and "QRScanner" in ios_main
    for marker in ("max-width:420px", "orientation:landscape",
                   "min-height:44px"):
        assert marker in css, marker
    print("9) New UI + functions: analyze/options/settings/stats/"
          "retry-clear, offline responsive UI, GitHub release workflow OK")


if __name__ == "__main__":
    test_password_and_config()
    test_cookie_export()
    test_qr_login_flow()
    test_flask_local_vs_server()
    test_bundled_vendor_tools()
    test_import_old_login_and_private_build()
    test_public_telegram_no_login()
    test_server_mode_setup_page()
    test_new_ui_and_functions()
    print("\nALL CORE TESTS PASSED")
