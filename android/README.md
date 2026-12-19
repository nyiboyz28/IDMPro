# IDM Pro by Nyiboyz — Android companion app

GitHub Actions builds `IDMPro-by-Nyiboyz-Android.apk` automatically
on every release. Install it on the phone (allow "install unknown
apps" for your browser/file manager once).

First open: start IDM Pro on the PC in **Server mode**, scan the QR
code in **Guide → Phone / server mode**, log in with the dashboard
password. After that the app remembers the PC.

Features: full responsive UI, share links from Telegram/YouTube/
etc. straight into the download box, import .txt links, save
finished files to the phone Downloads folder.

The download engine runs on the PC, so downloads are full speed
and private Telegram/RedNote logins stay on the PC. A fully
standalone phone engine is a later port.

Optional update-safe signing: add GitHub secrets
`ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`,
`ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`. Without them GitHub
signs with a debug key and a new version may need uninstall first.

Personal, non-commercial use only. Copyright (c) 2026 Nyiboyz.
