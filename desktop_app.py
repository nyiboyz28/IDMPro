"""IDM Pro desktop app.

One window, no external browser:
- The existing downloader dashboard runs inside the app window.
- Telegram login is a QR code inside the app (scan with your phone).
- RedNote login opens inside the app; scan its QR code with the
  RedNote app and the login cookies are saved for the downloader.
- At start you choose Local only, or Server (other devices on your
  Wi-Fi/LAN can open the dashboard after logging in).

Everything needed (Python, Telethon, yt-dlp, aria2, ffmpeg, the web
engine) is bundled by the installer; the user installs nothing else.
"""

import asyncio
import os
import socket
import sys
import threading

import app_paths
import cookie_export
import telegram_qr

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QFileDialog, QHBoxLayout,
    QInputDialog,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QRadioButton, QToolBar, QVBoxLayout, QWidget,
)

CHROME_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
             "AppleWebKit/537.36 (KHTML, like Gecko) "
             "Chrome/126.0.0.0 Safari/537.36")
REDNOTE_URL = "https://www.xiaohongshu.com/"


def lan_ip():
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except OSError:
        return socket.gethostbyname(socket.gethostname())


def free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


class ModeDialog(QDialog):
    """Ask Local only vs Server at start (can be remembered)."""

    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("IDM Pro by Nyiboyz - Start")
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("<b>How do you want to run IDM Pro?</b>"))
        credit = QLabel("by Nyiboyz · Personal, non-commercial use only")
        credit.setStyleSheet("color: gray; font-size: 11px;")
        layout.addWidget(credit)

        self.local_radio = QRadioButton(
            "Local only - just this PC (recommended)")
        self.server_radio = QRadioButton(
            "Server - phones / other PCs on my Wi-Fi can also open it")
        if config.get("mode") == "server":
            self.server_radio.setChecked(True)
        else:
            self.local_radio.setChecked(True)
        layout.addWidget(self.local_radio)
        layout.addWidget(self.server_radio)

        self.password_label = QLabel(
            "Set a dashboard password for other devices "
            "(you will type it on the phone/other PC):")
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("At least 8 characters")
        layout.addWidget(self.password_label)
        layout.addWidget(self.password_edit)

        self.remember = QCheckBox("Remember my choice, don't ask again")
        self.remember.setChecked(bool(config.get("remember_mode")))
        layout.addWidget(self.remember)

        buttons = QHBoxLayout()
        start = QPushButton("Start")
        start.setDefault(True)
        start.clicked.connect(self._start)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        buttons.addStretch(1)
        buttons.addWidget(cancel)
        buttons.addWidget(start)
        layout.addLayout(buttons)

        self.local_radio.toggled.connect(self._refresh)
        self.server_radio.toggled.connect(self._refresh)
        self._refresh()

    def _needs_password(self):
        return (self.server_radio.isChecked()
                and not app_paths.has_server_password(self.config))

    def _refresh(self):
        show = self._needs_password()
        self.password_label.setVisible(show)
        self.password_edit.setVisible(show)

    def _start(self):
        if self._needs_password():
            password = self.password_edit.text()
            if len(password) < 8:
                QMessageBox.warning(
                    self, "Password too short",
                    "Server mode needs a dashboard password of at "
                    "least 8 characters, so other people on the "
                    "network cannot use your downloader.")
                return
            app_paths.set_server_password(self.config, password)
        self.config["mode"] = ("server" if self.server_radio.isChecked()
                               else "local")
        self.config["remember_mode"] = self.remember.isChecked()
        app_paths.save_config(self.config)
        self.accept()


class QrLoginThread(QThread):
    qr_png = Signal(bytes)
    status = Signal(str)
    succeeded = Signal(str)
    failed = Signal(str)
    need_password = Signal()

    def __init__(self, data_path, api_id, api_hash, parent=None):
        super().__init__(parent)
        self.data_path = data_path
        self.api_id = api_id
        self.api_hash = api_hash
        self.cancelled = False
        self.password = None
        self._password_event = threading.Event()

    def ask_password(self):
        self.need_password.emit()
        self._password_event.wait()
        return self.password

    def provide_password(self, password):
        self.password = password
        self._password_event.set()

    def cancel(self):
        self.cancelled = True
        self._password_event.set()

    def run(self):
        try:
            name = asyncio.run(telegram_qr.qr_login(
                self.data_path, self.api_id, self.api_hash,
                on_qr=lambda url: self.qr_png.emit(
                    telegram_qr.qr_png_bytes(url)),
                on_status=self.status.emit,
                ask_password=self.ask_password,
                is_cancelled=lambda: self.cancelled,
            ))
            self.succeeded.emit(name)
        except asyncio.CancelledError:
            self.failed.emit("Telegram login cancelled.")
        except Exception as exc:  # show the real reason, plainly
            self.failed.emit(f"{type(exc).__name__}: {exc}")


class TelegramQrDialog(QDialog):
    def __init__(self, data_path, parent=None):
        super().__init__(parent)
        self.data_path = data_path
        self.setWindowTitle("Telegram Login (QR)")
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        self.status_label = QLabel("Starting Telegram login...")
        self.status_label.setWordWrap(True)
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_label)

        self.qr_label = QLabel()
        self.qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_label.setMinimumSize(280, 280)
        layout.addWidget(self.qr_label)

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self._cancel)
        layout.addWidget(self.cancel_button)

        self.thread = None

    def start(self):
        credentials = telegram_qr.load_api_credentials(self.data_path)
        if not credentials:
            credentials = self._ask_api_credentials()
            if not credentials:
                self.reject()
                return
        api_id, api_hash = credentials
        self.thread = QrLoginThread(self.data_path, api_id, api_hash, self)
        self.thread.qr_png.connect(self._show_qr)
        self.thread.status.connect(self.status_label.setText)
        self.thread.need_password.connect(self._ask_2fa_password)
        self.thread.succeeded.connect(self._succeeded)
        self.thread.failed.connect(self._failed)
        self.thread.start()

    def _ask_api_credentials(self):
        # Easiest path for existing users: reuse the old Downloader
        # folder's config + session, so nothing has to be typed and
        # no QR scan is needed.
        box = QMessageBox(self)
        box.setWindowTitle("Telegram setup")
        box.setText(
            "Telegram still needs an api_id/api_hash pair behind the "
            "QR login (Telegram requires it for every third-party "
            "app).\n\nIf you used the old Downloader, import its "
            "folder and you will not need to type anything - your "
            "existing Telegram login is reused.")
        import_button = box.addButton(
            "Import old Downloader folder",
            QMessageBox.ButtonRole.AcceptRole)
        manual_button = box.addButton(
            "Enter api_id/api_hash manually",
            QMessageBox.ButtonRole.ActionRole)
        howto_button = box.addButton(
            "How to get api_id/api_hash",
            QMessageBox.ButtonRole.HelpRole)
        later_button = box.addButton(
            "Setup later (public videos still work)",
            QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is import_button:
            folder = QFileDialog.getExistingDirectory(
                self, "Choose your old Downloader folder")
            if folder:
                try:
                    credentials, session_imported = \
                        telegram_qr.import_existing_login(
                            self.data_path, folder)
                    if session_imported:
                        QMessageBox.information(
                            self, "Telegram",
                            "Imported. Your existing Telegram login "
                            "will be reused - no QR scan needed.")
                    return credentials
                except Exception as exc:
                    QMessageBox.warning(self, "Import failed", str(exc))
            return self._ask_api_credentials_manual()
        if box.clickedButton() is manual_button:
            return self._ask_api_credentials_manual()
        if box.clickedButton() is howto_button:
            self._show_howto()
            return self._ask_api_credentials()
        # Setup later: Telegram login is optional. Public Telegram
        # videos and all other links download without it.
        return None

    def _show_howto(self):
        box = QMessageBox(self)
        box.setWindowTitle("How to get api_id / api_hash (free, once)")
        box.setText(
            "Telegram requires these two values for every third-party "
            "app, even for QR login. They are free and you get them "
            "once:\n\n"
            "1. Open my.telegram.org in a browser and log in with "
            "your phone number. Telegram sends the confirmation code "
            "inside the Telegram app.\n"
            "2. Click 'API development tools'.\n"
            "3. Fill the short form: App title = IDM Pro, Short name "
            "= idmpro, Platform = Desktop, then Create application.\n"
            "4. Copy 'App api_id' (a number) and 'App api_hash' "
            "(a long string). Treat api_hash like a password - "
            "never share it.\n"
            "5. Come back here, choose 'Enter api_id/api_hash "
            "manually', paste them, then scan the QR code.\n\n"
            "No hurry: public Telegram videos and other links work "
            "without this. Only private Telegram videos need it, "
            "and you can set it up later any time from the "
            "'Telegram Login (QR)' button.")
        open_button = box.addButton(
            "Open my.telegram.org", QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Close)
        box.exec()
        if box.clickedButton() is open_button:
            QDesktopServices.openUrl(QUrl("https://my.telegram.org/apps"))

    def _ask_api_credentials_manual(self):
        QMessageBox.information(
            self, "One-time Telegram setup",
            "Telegram requires every app to have its own api_id and "
            "api_hash (free, from my.telegram.org/apps). This is asked "
            "only once. After that, login is by QR code like "
            "Telegram Web - no phone number or OTP in this app.")
        api_id_text, ok = QInputDialog.getText(
            self, "Telegram api_id", "Enter your api_id (number):")
        if not ok or not api_id_text.strip().isdigit():
            return None
        api_hash, ok = QInputDialog.getText(
            self, "Telegram api_hash", "Enter your api_hash:")
        if not ok or not api_hash.strip():
            return None
        api_id = int(api_id_text.strip())
        api_hash = api_hash.strip()
        telegram_qr.save_api_credentials(self.data_path, api_id, api_hash)
        return api_id, api_hash

    def _show_qr(self, png):
        pixmap = QPixmap()
        pixmap.loadFromData(png, "PNG")
        self.qr_label.setPixmap(pixmap.scaled(
            280, 280, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation))

    def _ask_2fa_password(self):
        password, ok = QInputDialog.getText(
            self, "Two-step verification",
            "Enter your Telegram two-step verification password:",
            QLineEdit.EchoMode.Password)
        self.thread.provide_password(password if ok else None)

    def _succeeded(self, name):
        QMessageBox.information(
            self, "Telegram", f"Logged in as {name}. "
            "Private Telegram videos can now be downloaded.")
        self.accept()

    def _failed(self, message):
        if "cancelled" not in message.lower():
            QMessageBox.warning(self, "Telegram login", message)
        self.reject()

    def _cancel(self):
        if self.thread and self.thread.isRunning():
            self.thread.cancel()
        else:
            self.reject()

    def closeEvent(self, event):
        if self.thread and self.thread.isRunning():
            self.thread.cancel()
        super().closeEvent(event)


class RedNoteLoginDialog(QDialog):
    """RedNote's own login page inside the app; scan its QR code with
    the RedNote phone app. Cookies are saved for the downloader."""

    def __init__(self, data_path, parent=None):
        super().__init__(parent)
        self.data_path = data_path
        self.cookies = {}
        self.setWindowTitle("RedNote Login")
        self.resize(980, 720)

        layout = QVBoxLayout(self)
        info = QLabel(
            "Log in to RedNote here: scan the QR code with the RedNote "
            "app on your phone (if you see a phone-number form, tap "
            "the QR icon in the corner of the login box). When your "
            "profile/feed appears, press <b>Save login &amp; close</b>.")
        info.setWordWrap(True)
        layout.addWidget(info)

        # Persistent profile inside the app-data folder, so the login
        # survives restarts and no external browser is involved.
        self.profile = QWebEngineProfile("IDMProRedNote", self)
        profile_path = os.path.join(data_path, "webprofile")
        self.profile.setPersistentStoragePath(profile_path)
        self.profile.setCachePath(os.path.join(profile_path, "cache"))
        self.profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy
            .ForcePersistentCookies)
        self.profile.setHttpUserAgent(CHROME_UA)
        store = self.profile.cookieStore()
        store.cookieAdded.connect(self._on_cookie)
        store.loadAllCookies()

        self.view = QWebEngineView(self)
        self.view.setPage(QWebEnginePage(self.profile, self.view))
        self.view.load(QUrl(REDNOTE_URL))
        layout.addWidget(self.view, 1)

        buttons = QHBoxLayout()
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Save login && close")
        save.setDefault(True)
        save.clicked.connect(self._save)
        buttons.addStretch(1)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

    def _on_cookie(self, cookie):
        try:
            expires = cookie.expirationDate()
            expires_ts = (expires.toSecsSinceEpoch()
                          if expires.isValid() else 0)
        except Exception:
            expires_ts = 0
        item = {
            "name": bytes(cookie.name()).decode("utf-8", "ignore"),
            "value": bytes(cookie.value()).decode("utf-8", "ignore"),
            "domain": cookie.domain(),
            "path": cookie.path() or "/",
            "expires": expires_ts,
            "secure": cookie.isSecure(),
            "http_only": cookie.isHttpOnly(),
        }
        key = (item["domain"], item["path"], item["name"])
        self.cookies[key] = item

    def _save(self):
        path = os.path.join(self.data_path, "cookies.txt")
        ok, message = cookie_export.save_rednote_cookies(
            list(self.cookies.values()), path)
        if ok:
            QMessageBox.information(self, "RedNote", message)
            self.accept()
        else:
            QMessageBox.warning(self, "RedNote", message)


class MainWindow(QMainWindow):
    def __init__(self, data_path, local_url, server_url=None):
        super().__init__()
        self.data_path = data_path
        self.setWindowTitle("IDM Pro by Nyiboyz")
        self.resize(1240, 840)
        self.setMinimumSize(900, 620)

        toolbar = QToolBar("Main", self)
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        telegram_button = QPushButton("Telegram Login (QR)")
        telegram_button.clicked.connect(self._telegram_login)
        toolbar.addWidget(telegram_button)

        rednote_button = QPushButton("RedNote Login")
        rednote_button.clicked.connect(self._rednote_login)
        toolbar.addWidget(rednote_button)

        folder_button = QPushButton("Open Downloads Folder")
        folder_button.clicked.connect(self._open_downloads)
        toolbar.addWidget(folder_button)

        about_button = QPushButton("About")
        about_button.clicked.connect(self._show_about)
        toolbar.addWidget(about_button)
        toolbar.addWidget(QLabel("  by Nyiboyz"))

        if server_url:
            label = QLabel(f"  Server mode: open {server_url} "
                           "on your phone/other PC and log in.")
            toolbar.addWidget(label)
        else:
            toolbar.addWidget(QLabel("  Local mode: this PC only."))

        self.view = QWebEngineView(self)
        self.view.load(QUrl(local_url))
        self.setCentralWidget(self.view)
        self.server = None

    def _telegram_login(self):
        dialog = TelegramQrDialog(self.data_path, self)
        dialog.show()
        dialog.start()

    def _show_about(self):
        QMessageBox.about(
            self, "About IDM Pro",
            "<b>IDM Pro by Nyiboyz</b><br>"
            "Copyright (c) 2026 Nyiboyz.<br><br>"
            "Personal, non-commercial use only. Do not sell this app "
            "or use it as part of a paid service without permission "
            "from Nyiboyz.<br><br>"
            "Bundled open-source components (Python, Qt/PySide6, "
            "Telethon, yt-dlp, aria2, ffmpeg) remain under their "
            "own licenses. See LICENSE.txt.")

    def _rednote_login(self):
        dialog = RedNoteLoginDialog(self.data_path, self)
        dialog.exec()

    def _open_downloads(self):
        path = os.path.join(self.data_path, "downloads")
        os.makedirs(path, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def closeEvent(self, event):
        if self.server is not None:
            threading.Thread(target=self.server.shutdown,
                             daemon=True).start()
        super().closeEvent(event)


def main():
    qt_app = QApplication(sys.argv)
    qt_app.setApplicationName("IDM Pro by Nyiboyz")
    qt_app.setOrganizationName("Nyiboyz")
    qt_app.setStyleSheet("""
        QMainWindow, QDialog { background: #0b1020; color: #f4f7ff; }
        QToolBar { background: #111a30; border: 0; spacing: 8px; padding: 8px; }
        QPushButton {
            background: #18223d; color: #f4f7ff; border: 1px solid #2b3a5f;
            border-radius: 11px; padding: 9px 14px; font-weight: 700;
        }
        QPushButton:hover { background: #1e2c4e; border-color: #38bdf8; }
        QPushButton:pressed { background: #2563eb; }
        QLabel { color: #dbe4f5; }
        QLineEdit {
            background: #111a30; color: #ffffff; border: 1px solid #2b3a5f;
            border-radius: 11px; padding: 10px 12px;
        }
        QRadioButton, QCheckBox { color: #dbe4f5; spacing: 8px; padding: 4px; }
        QMessageBox { background: #111a30; }
    """)

    data_path = app_paths.data_dir()
    config = app_paths.load_config()

    if not config.get("remember_mode"):
        dialog = ModeDialog(config)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return 0
        config = app_paths.load_config()

    mode = config.get("mode", "local")
    os.environ["IDMPRO_MODE"] = mode
    os.chdir(data_path)

    # Import the dashboard only after mode/data folder are decided.
    import app as dashboard
    from werkzeug.serving import make_server

    if mode == "server":
        host, port = "0.0.0.0", 5000
        server_url = f"http://{lan_ip()}:{port}"
    else:
        host, port = "127.0.0.1", free_port()
        server_url = None

    try:
        server = make_server(host, port, dashboard.app, threaded=True)
    except OSError as exc:
        QMessageBox.critical(
            None, "IDM Pro",
            f"Could not start on port {port} ({exc}). "
            "Is IDM Pro already running?")
        return 1
    threading.Thread(target=server.serve_forever, daemon=True).start()

    window = MainWindow(data_path, f"http://127.0.0.1:{port}/",
                        server_url=server_url)
    window.server = server
    window.show()
    return qt_app.exec()


if __name__ == "__main__":
    sys.exit(main())
