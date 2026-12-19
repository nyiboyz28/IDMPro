"""Prepare ffmpeg (and aria2 on Windows) in vendor/ for bundling.

Used by GitHub Actions on Windows/macOS/Linux and by local builds.
The end user never installs these separately.

ffmpeg comes from the `imageio-ffmpeg` pip package, which ships a
static ffmpeg binary for each platform (Windows, macOS Intel/Apple
Silicon, Linux). That avoids fragile direct-download URLs: the old
evermeet.cx macOS link started returning HTTP 410 Gone and broke
the macOS GitHub build on 2026-12-19.

aria2 is only bundled on Windows (official static build); on
macOS/Linux the app uses a system aria2c if present and otherwise
yt-dlp's parallel fragments, which is still fast for HLS/DASH.
"""

import os
import shutil
import sys
import time
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
VENDOR = os.path.join(ROOT, "vendor")
TEMP = os.path.join(ROOT, ".vendor-temp")


def download(url, filename, attempts=3):
    os.makedirs(TEMP, exist_ok=True)
    path = os.path.join(TEMP, filename)
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            print(f"Downloading {url} (attempt {attempt})")
            request = urllib.request.Request(
                url, headers={"User-Agent": "IDMPro-build/1.0"})
            with urllib.request.urlopen(request, timeout=300) as response, \
                    open(path, "wb") as out:
                shutil.copyfileobj(response, out, 1024 * 1024)
            return path
        except Exception as exc:  # retry transient network failures
            last_error = exc
            print(f"Download failed: {exc}")
            if attempt < attempts:
                time.sleep(5 * attempt)
    raise SystemExit(f"Could not download {url}: {last_error}")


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


def prepare_ffmpeg():
    """Copy the static ffmpeg from imageio-ffmpeg into vendor/."""
    dest_name = "ffmpeg.exe" if sys.platform.startswith("win") else "ffmpeg"
    dest = os.path.join(VENDOR, dest_name)
    if os.path.exists(dest):
        print(f"vendor/{dest_name} already present")
        return
    try:
        import imageio_ffmpeg
    except ImportError:
        raise SystemExit(
            "imageio-ffmpeg is not installed. It is listed in "
            "requirements-build.txt; install build requirements first.")
    source = imageio_ffmpeg.get_ffmpeg_exe()
    if not source or not os.path.exists(source):
        raise SystemExit("imageio-ffmpeg did not provide an ffmpeg binary")
    shutil.copy2(source, dest)
    if not dest_name.endswith(".exe"):
        os.chmod(dest, 0o755)
    print(f"vendor/{dest_name} ready (from imageio-ffmpeg)")


def main():
    os.makedirs(VENDOR, exist_ok=True)
    prepare_ffmpeg()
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
    print("Vendor tools:", sorted(os.listdir(VENDOR)))


if __name__ == "__main__":
    main()
