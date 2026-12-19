# IDM Pro by Nyiboyz — platforms & GitHub auto-release

Personal, non-commercial use only. Copyright (c) 2026 Nyiboyz.

## What builds automatically on GitHub

Upload this folder's **contents** to a GitHub repo (so `app.py`,
`desktop_app.py`, `.github/` are at the repo root), then:

**Automatic:** every change pushed to the `main` branch builds
all platforms and publishes a **new version** by itself
(`v1.0.0` → `v1.0.1` → `v1.0.2` ...). Just upload/edit files on
GitHub web and commit to `main` — no PC build, no terminal.

Manual release is also available: **Actions** →
**Build and Release IDM Pro by Nyiboyz** → **Run workflow**
(optionally type a version). Creating a tag like `v1.0.0` in the
GitHub web UI also works. The **Releases** page gets the
downloads attached automatically, with `SHA256SUMS.txt`.

| Platform | Release file | Notes |
|---|---|---|
| Windows 10/11 x64 | `IDMPro-by-Nyiboyz-Windows-Setup.exe` + Portable zip | Unsigned: SmartScreen may say "unknown publisher" → More info → Run anyway. |
| macOS Apple Silicon | `IDMPro-by-Nyiboyz-macOS.zip` | Unsigned: first open = right-click app → Open. Intel Mac build is not included yet. |
| Linux x64 | `IDMPro-by-Nyiboyz-Linux-x64.tar.gz` | Extract → `./run-idmpro.sh`. Needs a normal desktop (Qt WebEngine libraries). |
| Android | `IDMPro-by-Nyiboyz-Android.apk` | Companion app: scan server QR, full UI, share links into it, save files to phone. Engine runs on PC. |
| iPhone / iPad | Home-screen app (PWA) + unsigned iOS build | Apple signing needed to install the native app on real iPhones. See below. |

## Android & iOS — honest current state

The download engine (Telethon + yt-dlp + ffmpeg/aria2 + Qt WebEngine)
is a desktop engine. It does not honestly fit inside a phone app yet:

- Qt WebEngine does not run on Android/iOS (Qt WebView is a different,
  limited module), and PySide6 iOS support is brand new with
  third-party package limits.
- iOS also requires an Apple Developer account (about $99/year),
  code signing, and App Store review; a general downloader app is
  often rejected or restricted there.
- Bundling ffmpeg/aria2 binaries inside APK/IPA needs separate
  native builds per phone CPU.

So phones use the app like this today — it feels like a real app:

1. On the PC, start IDM Pro in **Server mode**.
2. In the app: **Guide → Phone / server mode** → scan the QR code
   with the phone (same Wi-Fi), log in with the dashboard password.
3. Phone browser menu → **Add to Home Screen**. IDM Pro now opens
   full-screen from its own icon, with the same new UI, downloads,
   library, Telegram setup guide and settings. Downloads run on
   the PC at full speed; finished files can be saved to the phone
   from Library (⬇ button).

An Android companion APK and an iOS companion app are now in
the repo (`android/`, `ios/`) and build in the same workflow.
They connect to the PC engine. A fully standalone phone engine
(no PC) is still a later port, and iOS installation on real
phones still needs Apple signing/TestFlight.

## Never upload these to GitHub

`private_api.json`, `telegram_session.session`, `tg_config.json`,
`cookies.txt`, `app_config.json`, `jobs.json`, `downloads/`.
They are logins/secrets. `.gitignore` already blocks them, and the
workflow fails the build if it finds them. A build containing
`private_api.json` is personal-only and must never be shared.

## Signing (optional, later)

- Windows SmartScreen warning disappears only with a paid code
  signing certificate.
- macOS Gatekeeper warning disappears only with Apple Developer
  signing + notarization (certificates stored as GitHub secrets).
- The workflow is ready to add those steps when accounts exist;
  unsigned builds still work with the one-time "Open anyway" steps
  above.
