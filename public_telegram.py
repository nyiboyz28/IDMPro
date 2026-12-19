"""Download PUBLIC Telegram channel videos without any login.

Public posts are visible on the open web: t.me/<channel>/<msg>?embed=1
is the page Telegram gives to any visitor, and for many videos it
contains a direct MP4 link. No api_id/api_hash, no account, no QR.

Limits (Telegram's, not ours): private chats/groups and t.me/c/ links
never work this way, some large videos are only playable inside
Telegram's apps (no direct file in the embed page), and the web file
may not be the original quality. For those, set up Telegram login
(api_id/api_hash once + QR) and the app downloads the original file
through your account instead.
"""

import html
import json
import os
import re
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
              "AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/126.0.0.0 Safari/537.36")
CHUNK_SIZE = 2 * 1024 * 1024
WORKERS = 8


class PublicUnavailable(Exception):
    """This post has no public direct video file."""


def parse_public_link(url):
    """Return (username, message_id) for public post links, else None.

    Accepts t.me/<channel>/<msg>, t.me/s/<channel>/<msg> and topic
    links t.me/<channel>/<topic>/<msg>. Private t.me/c/... links
    return None.
    """
    match = re.search(
        r't\.me/(?:s/)?([A-Za-z][A-Za-z0-9_]{3,})/(\d+)(?:/(\d+))?', url)
    if not match:
        return None
    username, first, second = match.groups()
    if username.lower() in ("c", "s", "joinchat", "addstickers"):
        return None
    return username, int(second) if second else int(first)


def embed_url(username, message_id):
    return f"https://t.me/{username}/{message_id}?embed=1"


def extract_video_url(page_html):
    """Find the direct video file in a Telegram embed page, if any."""
    candidates = []
    patterns = [
        r'<video[^>]+src="([^"]+)"',
        r'<source[^>]+src="([^"]+)"',
        r'<meta[^>]+property="og:video(?::url)?"[^>]+content="([^"]+)"',
        r'<meta[^>]+content="([^"]+)"[^>]+property="og:video(?::url)?"',
    ]
    for pattern in patterns:
        for found in re.findall(pattern, page_html, re.IGNORECASE):
            url = html.unescape(found).strip()
            if url and url not in candidates:
                candidates.append(url)
    for url in candidates:
        if ".mp4" in url.lower():
            return url
    return candidates[0] if candidates else None


def _request(url, headers=None, timeout=30):
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT, **(headers or {})})
    return urllib.request.urlopen(req, timeout=timeout)


def fetch_public_video_url(url, log_hook):
    parsed = parse_public_link(url)
    if not parsed:
        raise PublicUnavailable(
            "This is not a public Telegram post link "
            "(private chats/groups and t.me/c/ links need Telegram "
            "login setup).")
    username, message_id = parsed
    log_hook(f"🌐 Public Telegram post @{username}/{message_id} - "
             "trying without login...")
    try:
        with _request(embed_url(username, message_id)) as response:
            page = response.read().decode("utf-8", "ignore")
    except Exception as exc:
        raise PublicUnavailable(
            f"Could not open the public post page ({exc}).")
    video_url = extract_video_url(page)
    if not video_url:
        raise PublicUnavailable(
            "Telegram does not offer a direct file for this video on "
            "the public web (it may be large, restricted, or "
            "app-only). Set up Telegram login to download the "
            "original file through your account.")
    return video_url


class _Progress:
    def __init__(self, total, filename, progress_hook):
        self.total = total
        self.filename = filename
        self.progress_hook = progress_hook
        self.samples = []
        self.last_emit = 0.0
        self.lock = threading.Lock()

    def update(self, completed, force=False):
        with self.lock:
            now = time.monotonic()
            self.samples.append((now, completed))
            self.samples = [s for s in self.samples if now - s[0] <= 5]
            if not force and now - self.last_emit < 0.25:
                return
            self.last_emit = now
            if len(self.samples) >= 2:
                t0, b0 = self.samples[0]
                speed = (completed - b0) / (now - t0) if now > t0 else 0
            else:
                speed = 0
            eta = int((self.total - completed) / speed) if speed > 0 else 0
            eta_str = (f"{eta // 3600}:{(eta % 3600) // 60:02d}:{eta % 60:02d}"
                       if eta >= 3600 else f"{eta // 60:02d}:{eta % 60:02d}")
            self.progress_hook({
                "status": "downloading",
                "_percent_str": f"{completed / self.total * 100:.1f}%"
                                if self.total else "0%",
                "_speed_str": f"{speed / 1024 / 1024:.2f} MiB/s",
                "_eta_str": eta_str,
                "filename": self.filename,
            })


def _probe_total(media_url):
    """Return (total_bytes, supports_range)."""
    try:
        with _request(media_url, {"Range": "bytes=0-0"}) as response:
            if response.status == 206:
                content_range = response.headers.get("Content-Range", "")
                match = re.search(r"/(\d+)$", content_range)
                if match:
                    return int(match.group(1)), True
            length = response.headers.get("Content-Length")
            return (int(length) if length else None), False
    except Exception:
        return None, False


def download_http_file(media_url, final_path, resume_key,
                       progress_hook, log_hook, cancel_check):
    """Parallel range download with resume; sequential fallback."""
    os.makedirs(os.path.dirname(final_path) or ".", exist_ok=True)
    part_path = final_path + ".part"
    state_path = part_path + ".json"
    total, supports_range = _probe_total(media_url)

    if not total or not supports_range or total < CHUNK_SIZE:
        return _download_sequential(
            media_url, final_path, total, progress_hook, log_hook,
            cancel_check)

    chunk_count = (total + CHUNK_SIZE - 1) // CHUNK_SIZE
    done = set()
    completed = 0
    try:
        if os.path.getsize(part_path) == total:
            with open(state_path) as f:
                state = json.load(f)
            if state.get("key") == resume_key and state.get("total") == total:
                done = {i for i in state.get("done", [])
                        if isinstance(i, int) and 0 <= i < chunk_count}
                completed = sum(
                    min(CHUNK_SIZE, total - i * CHUNK_SIZE) for i in done)
    except Exception:
        done, completed = set(), 0

    fh = open(part_path, "r+b" if done else "w+b")
    if not done:
        fh.truncate(total)
    progress = _Progress(total, final_path, progress_hook)
    lock = threading.Lock()
    state = {"completed": completed, "last_save": 0.0}

    def save_state():
        tmp = state_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"key": resume_key, "total": total,
                       "done": sorted(done)}, f)
        os.replace(tmp, state_path)

    def fetch_chunk(index):
        if cancel_check():
            raise KeyboardInterrupt("Aborted")
        start = index * CHUNK_SIZE
        end = min(start + CHUNK_SIZE, total) - 1
        expected = end - start + 1
        last_error = None
        for attempt in range(5):
            try:
                with _request(media_url,
                              {"Range": f"bytes={start}-{end}"}) as r:
                    data = r.read()
                if len(data) == expected:
                    break
                last_error = IOError(f"short read {len(data)}/{expected}")
            except Exception as exc:
                last_error = exc
            time.sleep(min(0.5 * 2 ** attempt, 8))
        else:
            raise last_error
        with lock:
            fh.seek(start)
            fh.write(data)
            done.add(index)
            state["completed"] += len(data)
            progress.update(state["completed"])
            now = time.monotonic()
            if now - state["last_save"] > 2:
                state["last_save"] = now
                fh.flush()
                save_state()

    pending = [i for i in range(chunk_count) if i not in done]
    log_hook(f"⚡ Public download: {min(WORKERS, len(pending))} "
             "connections, no login needed")
    progress.update(completed, force=True)
    try:
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            list(pool.map(fetch_chunk, pending))
    except BaseException:
        fh.flush()
        save_state()
        fh.close()
        raise
    fh.close()
    if state["completed"] != total:
        save_state()
        raise IOError(f"Incomplete download: {state['completed']}/{total}")
    os.replace(part_path, final_path)
    try:
        os.remove(state_path)
    except OSError:
        pass
    progress.update(total, force=True)


def _download_sequential(media_url, final_path, total,
                         progress_hook, log_hook, cancel_check):
    part_path = final_path + ".part"
    progress = _Progress(total or 0, final_path, progress_hook)
    completed = 0
    log_hook("📥 Public download (single connection, no login needed)")
    with _request(media_url) as response, open(part_path, "wb") as fh:
        if not progress.total:
            length = response.headers.get("Content-Length")
            progress.total = int(length) if length else 0
        while True:
            if cancel_check():
                raise KeyboardInterrupt("Aborted")
            block = response.read(512 * 1024)
            if not block:
                break
            fh.write(block)
            completed += len(block)
            progress.update(completed)
    os.replace(part_path, final_path)
    if progress.total:
        progress.update(progress.total, force=True)


def download_public(url, job_id, progress_hook, log_hook, cancel_check):
    """Download a public Telegram post video without login."""
    video_url = fetch_public_video_url(url, log_hook)
    final_path = f"downloads/{job_id}_telegram_media.mp4"
    download_http_file(video_url, final_path, resume_key=url,
                       progress_hook=progress_hook, log_hook=log_hook,
                       cancel_check=cancel_check)
    log_hook("✅ Public Telegram download complete (no login used).")
    return final_path
