IDM Pro by Nyiboyz - Desktop App with Installer
Copyright (c) 2026 Nyiboyz. Personal, non-commercial use only.
Do not sell this app or use it in a paid service. See LICENSE.txt.
====================================

YES, this is possible. This folder is the prepared app project:
your fast downloader (parallel Telegram + aria2) inside a real
desktop window, with QR logins and a one-file Windows installer.
The end user installs NOTHING else: no Python, no browser, no
aria2/ffmpeg setup - everything is inside the installer.

WHAT THE APP DOES
-----------------
- At start it asks: "Local only" (just this PC) or "Server"
  (phones/other PCs on your Wi-Fi can open the dashboard too).
  You can tick "Remember my choice".
  Server mode asks you to set a dashboard password once; other
  devices must log in with it. This PC never has to log in.
  The toolbar shows the address to open on the phone, e.g.
  http://192.168.1.10:5000
- Telegram login is OPTIONAL and can be set up later. Public
  Telegram channel videos (t.me/channelname/123) download with
  NO login, no api keys - the app reads Telegram's public embed
  page and downloads the direct file in parallel. Limits: private
  chats/groups and t.me/c/ links never work without login, some
  large videos have no direct public file, and the public file
  may not be original quality. The dashboard shows a banner
  explaining this with a "Setup later" button, and the Telegram
  dialog has a "How to get api_id/api_hash" guide with steps:
  my.telegram.org -> log in -> API development tools -> create
  app (title IDM Pro, short name idmpro, platform Desktop) ->
  copy App api_id + App api_hash -> enter once -> scan QR.
  Server mode also has the full guide inside its web page: the
  login page shows the short guide, and after unlocking, the
  "Telegram Setup" page (/telegram-setup) has the full guide,
  api_id/api_hash fields, the QR code to scan, and the 2FA
  password step - so a phone/other PC on the LAN can complete
  setup without touching the app window. LAN devices must log
  in to the dashboard first; only enter api_hash on trusted
  home Wi-Fi, never expose server mode to the internet.
- Telegram Login (QR) button: shows a QR code in the app.
  Scan it in Telegram on your phone:
  Settings -> Devices -> Link Desktop Device.
  Like Telegram Web. No phone number / OTP typed in the app.
  If your account has two-step verification, it asks for that
  password after the scan. The QR refreshes itself if it expires.
  One-time only: Telegram requires every app to have an api_id /
  api_hash (free from my.telegram.org/apps) - even QR login sends
  them behind the scenes, there is no way around Telegram's rule.
  But you should not have to type them:
  - If you used the old Downloader, choose "Import old Downloader
    folder" at first Telegram login. Your api keys AND your
    existing Telegram login are reused - no typing, no QR scan.
  - Personal installer only: copy private_api.example.json to
    private_api.json, put your own api_id/api_hash in it, then
    build. First login is then QR-only on any PC. WARNING: never
    share an installer built this way - anyone could extract your
    api_hash, and abuse could get those credentials banned.
  - Otherwise the app asks for the two values once, then QR only.
- RedNote Login button: opens RedNote's own login page INSIDE
  the app (no external browser). Scan the QR code with the
  RedNote phone app, wait until your feed/profile appears, then
  press "Save login & close". The login cookies are saved for
  the downloader. Cookies expire after a while - just log in
  again the same way when downloads start asking for login.
- Downloads, Telegram session, RedNote cookies and settings are
  kept in %APPDATA%\IDMPro (not Program Files), so updating or
  uninstalling the app does not delete your logins/downloads.
  "Open Downloads Folder" button opens the download folder.
  NEVER share that folder: it contains your Telegram login.

HOW TO BUILD THE INSTALLER (on a Windows PC, GUI only)
-----------------------------------------------------
A Windows installer must be built on Windows, so this last step
runs on your PC - but it is one double-click:
1. Extract this zip somewhere, e.g. Desktop\IDMProApp.
2. Make sure Python 3.12 is installed on the BUILD pc
   (python.org, tick "Add python.exe to PATH").
   Only the build PC needs Python - your users do not.
3. Double-click build_installer.bat and wait. It will:
   - create a build environment and install all requirements,
   - download aria2c.exe + ffmpeg.exe to bundle inside,
   - build the app with PyInstaller,
   - install Inno Setup via winget if missing,
   - produce Output\IDMPro-Setup.exe
   First build downloads a few hundred MB and can take several
   minutes. The installer will be roughly 200-300 MB because it
   contains a full web engine + ffmpeg. That is the price of
   "no browser / nothing else needed".
4. Test IDMPro-Setup.exe on your PC: install, choose Local,
   Telegram QR login, RedNote login, download one private
   Telegram video and one RedNote video. Then try Server mode
   from your phone on the same Wi-Fi.

HONEST LIMITS / NOT YET TESTED
------------------------------
- I tested the core logic here (QR flow with a fake Telegram
  client incl. expiry refresh + 2FA, RedNote cookie export,
  local-vs-server login rules, bundled aria2/ffmpeg detection,
  password hashing) - all passed, see test_core.py.
- I could NOT build or run the Windows .exe/installer from here,
  and the app window itself is untested on Windows. If the build
  or first run shows an error, send me a screenshot of the exact
  error text and I will fix that step. Do not guess-fix randomly.
- The installer is not code-signed, so Windows SmartScreen may
  warn "unknown publisher" (More info -> Run anyway). Signing
  needs a paid certificate; fine for personal/friend use.
- Server mode is for your home LAN only. Do NOT port-forward it
  to the internet: it is HTTP, and anyone who gets in can use
  your Telegram/RedNote logins. For outside access use a VPN
  (e.g. Tailscale) instead.
- RedNote may sometimes show a captcha/verification in the login
  window; complete it there like in a browser. If RedNote ever
  blocks the embedded window, tell me what it shows.
- Do not put your own api_hash into an installer you share with
  other people. Each user should enter their own api_id/api_hash
  on first Telegram login, like the app asks.

FILES
-----
desktop_app.py          app window, mode chooser, QR + RedNote dialogs
app.py                  dashboard (fast version, local/server aware)
telegram_engine.py      fast parallel Telegram downloader
movie_link_downloader.py yt-dlp + aria2 fast downloader
telegram_qr.py          Telegram QR login flow
public_telegram.py      public Telegram videos without login
cookie_export.py        RedNote cookies -> cookies.txt for yt-dlp
app_paths.py            data folder, config, password hashing
static/                 dashboard web UI (shown inside the app)
IDMPro.spec             PyInstaller build recipe
installer.iss           Inno Setup installer recipe
build_installer.bat     double-click to build IDMPro-Setup.exe
build_vendor.ps1        downloads aria2/ffmpeg to bundle
requirements*.txt       Python requirements (bundled for users)
icon.ico / icon.png     app icon
test_core.py            core tests (python test_core.py)

NEW UI + FUNCTIONS (2026-12-19)
- Complete redesign, like a real app: sidebar on PC/tablet,
  bottom navigation on phones, dark/light theme, English/Myanmar
  language switch, no internet/CDN needed for the UI itself.
- Analyze link before downloading (title, thumbnail, duration,
  available quality). Paste button, import links from .txt,
  drag & drop links.
- Quality choices: Best, 4K/2K/1080p/720p/480p/360p, M4A audio,
  MP3 320k audio. Options: subtitles, whole playlist, save
  thumbnail, notify when done.
- Downloads page: filter All/Active/Paused/Finished/Failed,
  retry failed, clear finished, source badge, details/logs.
- Library: search, sort, play, save to this device, rename,
  delete. Stats: active/queued/files/storage.
- Settings page: downloads at same time (live), speed limit,
  default quality/subtitles/playlist. Saved on the device.
- Guide page: Telegram, RedNote, speed tips, and phone/server
  QR code. Phones can Add to Home Screen for an app icon.

GITHUB AUTO-RELEASE (Windows / macOS / Linux)
- Read PLATFORMS.md. Short version: upload this folder's
  CONTENTS to a GitHub repo, then Actions -> Build and Release
  -> Run workflow -> version v1.0.0. The Release page gets
  Windows installer, macOS app zip and Linux tarball attached
  automatically. Android/iPhone use Server mode + Add to Home
  Screen today; native phone apps need a separate engine port
  (and an Apple Developer account for iOS) - see PLATFORMS.md.
- NEVER upload private_api.json, telegram_session.session,
  tg_config.json, cookies.txt or downloads/ to GitHub.
