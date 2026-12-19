"""Download ffmpeg (and aria2 on Windows) into vendor/ for bundling.

Used by GitHub Actions on Windows/macOS/Linux and by local builds.
The end user never installs these separately. aria2 is only bundled
on Windows (official static build); on macOS/Linux the app uses a
system aria2c if present and otherwise yt-dlp's parallel fragments,
which is still fast for HLS/DASH.
"""

import os
import shutil
import sys
import tarfile
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
VENDOR = os.path.join(ROOT, "vendor")
TEMP = os.path.join(ROOT, ".vendor-temp")


def download(url, filename):
    os.makedirs(TEMP, exist_ok=True)
    path = os.path.join(TEMP, filename)
    print(f"Downloading {url}")
    request = urllib.request.Request(
        url, headers={"User-Agent": "IDMPro-build/1.0"})
    with urllib.request.urlopen(request, timeout=300) as response, \
            open(path, "wb") as out:
        shutil.copyfileobj(response, out, 1024 * 1024)
    return path


def find_and_copy(folder, names, dest_name):
    for base, _dirs, files in os.walk(folder):
        for name in names:
            if name in files:
                source = os.path.join(base, name)
                dest = os.path.join(VENDOR, dest_name)
                shutil.copy2(source, dest)
                if not dest_name.endswith(".exe"):
                    os.chmod(dest, 0o755)
                print(f"vendor/{dest_name} ready")
                return True
    return False


def main():
    os.makedirs(VENDOR, exist_ok=True)
    if sys.platform.startswith("win"):
        if not os.path.exists(os.path.join(VENDOR, "aria2c.exe")):
            archive = download(
                "https://github.com/aria2/aria2/releases/download/"
                "release-1.37.0/aria2-1.37.0-win-64bit-build1.zip",
                "aria2.zip")
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(TEMP)
            if not find_and_copy(TEMP, ["aria2c.exe"], "aria2c.exe"):
                raise SystemExit("aria2c.exe not found in download")
        if not os.path.exists(os.path.join(VENDOR, "ffmpeg.exe")):
            archive = download(
                "https://www.gyan.dev/ffmpeg/builds/"
                "ffmpeg-release-essentials.zip", "ffmpeg.zip")
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(TEMP)
            if not find_and_copy(TEMP, ["ffmpeg.exe"], "ffmpeg.exe"):
                raise SystemExit("ffmpeg.exe not found in download")
    elif sys.platform == "darwin":
        if not os.path.exists(os.path.join(VENDOR, "ffmpeg")):
            archive = download(
                "https://evermeet.cx/ffmpeg/getrelease/zip",
                "ffmpeg-mac.zip")
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(TEMP)
            if not find_and_copy(TEMP, ["ffmpeg"], "ffmpeg"):
                raise SystemExit("ffmpeg not found in download")
    else:  # Linux x86_64 static ffmpeg
        if not os.path.exists(os.path.join(VENDOR, "ffmpeg")):
            archive = download(
                "https://johnvansickle.com/ffmpeg/releases/"
                "ffmpeg-release-amd64-static.tar.xz",
                "ffmpeg-linux.tar.xz")
            with tarfile.open(archive) as tf:
                tf.extractall(TEMP)
            if not find_and_copy(TEMP, ["ffmpeg"], "ffmpeg"):
                raise SystemExit("ffmpeg not found in download")
    print("Vendor tools:", sorted(os.listdir(VENDOR)))


if __name__ == "__main__":
    main()
