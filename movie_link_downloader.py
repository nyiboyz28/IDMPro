import glob
import os
import shutil

import yt_dlp

import app_paths


class GUILogger(object):
    """Only pass useful lines to the web UI.

    yt-dlp's debug output includes a line per fragment/progress tick.
    Forwarding all of it made the status API (polled every second)
    carry a flood of useless logs. Progress is already shown by the
    progress bar via progress_hook.
    """

    _KEEP = (
        'Destination:',
        'has already been downloaded',
        'Merging formats',
        'Deleting original',
        'Extracting URL',
        'Downloading webpage',
        'Downloading m3u8',
        'Downloading API JSON',
    )

    def __init__(self, log_hook):
        self.log_hook = log_hook

    def debug(self, msg):
        if any(marker in msg for marker in self._KEEP):
            self.log_hook(msg)

    def warning(self, msg):
        self.log_hook(msg)

    def error(self, msg):
        self.log_hook(msg)


def find_aria2c():
    """Find aria2c on PATH, or where winget installs it on Windows.

    aria2 downloads one direct file over many connections at once,
    which is much faster than yt-dlp's single connection for plain
    .mp4/.mkv links. (HLS/DASH streams already download fragments in
    parallel inside yt-dlp.)
    """
    if os.environ.get('DISABLE_ARIA2'):
        return None
    # Bundled copy inside the installer wins over anything installed.
    for name in ('aria2c.exe', 'aria2c'):
        bundled = os.path.join(app_paths.vendor_dir(), name)
        if os.path.exists(bundled):
            return bundled
    found = shutil.which('aria2c') or shutil.which('aria2c.exe')
    if found:
        return found
    local_app_data = os.environ.get('LOCALAPPDATA')
    if local_app_data:
        pattern = os.path.join(
            local_app_data, 'Microsoft', 'WinGet', 'Packages',
            'aria2.aria2*', '**', 'aria2c.exe')
        matches = glob.glob(pattern, recursive=True)
        if matches:
            return sorted(matches)[-1]
    return None


def build_opts(url, quality, progress_hook, log_hook, abort_hook, options=None):
    options = options or {}
    heights = {'2160p': 2160, '1440p': 1440, '1080p': 1080,
               '720p': 720, '480p': 480, '360p': 360}
    if quality in heights:
        h = heights[quality]
        format_str = (f'bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]/'
                      f'best[height<={h}][ext=mp4]/best[height<={h}]/best')
    elif quality in ('audio', 'audio_mp3'):
        format_str = 'bestaudio[ext=m4a]/bestaudio/best'
    else:
        format_str = 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'

    ydl_opts = {
        'outtmpl': 'downloads/%(title)s.%(ext)s',
        'format': format_str,
        'continuedl': True,
        # HLS/DASH: download 16 fragments at once (was 10).
        'concurrent_fragment_downloads': 16,
        # Bigger read buffer = fewer, larger disk writes.
        'buffersize': 1024 * 1024,
        'retries': 10,
        'fragment_retries': 10,
        'file_access_retries': 5,
        'socket_timeout': 30,
        'quiet': False,
        'noplaylist': not bool(options.get('playlist')),
        'writethumbnail': bool(options.get('thumbnail')),
        'logger': GUILogger(log_hook),
        'progress_hooks': [progress_hook],
        'match_filter': lambda info: abort_hook({'status': 'filtering'}),
        'http_headers': {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'},
    }

    if options.get('playlist'):
        ydl_opts['outtmpl'] = ('downloads/%(playlist_title)s/'
                               '%(playlist_index)03d - %(title)s.%(ext)s')
    if quality == 'audio_mp3':
        ydl_opts['postprocessors'] = [{
            'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3',
            'preferredquality': '320'}]
    if options.get('subtitles') and quality not in ('audio', 'audio_mp3'):
        ydl_opts.update({
            'writesubtitles': True,
            'writeautomaticsub': True,
            'subtitleslangs': ['en.*', 'my.*', 'all'],
            'subtitlesformat': 'srt/best',
        })
    speed_kbps = options.get('speed_limit_kbps') or 0
    try:
        speed_kbps = int(speed_kbps)
    except (TypeError, ValueError):
        speed_kbps = 0
    if speed_kbps > 0:
        ydl_opts['ratelimit'] = speed_kbps * 1024

    # Bundled ffmpeg (for merging video+audio) inside the installer.
    for name in ('ffmpeg.exe', 'ffmpeg'):
        bundled_ffmpeg = os.path.join(app_paths.vendor_dir(), name)
        if os.path.exists(bundled_ffmpeg):
            ydl_opts['ffmpeg_location'] = bundled_ffmpeg
            break

    aria2c = find_aria2c()
    if aria2c:
        # Direct files: 16 connections instead of 1.
        ydl_opts['external_downloader'] = aria2c
        ydl_opts['external_downloader_args'] = {
            'aria2c': [
                '-x', '16',          # connections per server
                '-s', '16',          # split file into 16 pieces
                '-k', '1M',          # minimum piece size
                '--file-allocation=none',
                '--summary-interval=1',
            ] + ([f'--max-download-limit={speed_kbps}K']
                 if speed_kbps > 0 else []),
        }
    else:
        # Optional: some servers throttle one long connection; asking
        # for the file in chunks can dodge that. Off by default
        # because a few servers mishandle Range requests. Enable with
        # YTDLP_HTTP_CHUNK_MB=10 if a site is slow for you.
        chunk_mb = os.environ.get('YTDLP_HTTP_CHUNK_MB')
        if chunk_mb:
            try:
                ydl_opts['http_chunk_size'] = int(chunk_mb) * 1024 * 1024
            except ValueError:
                pass

    if "rednote.com" in url or "xiaohongshu.com" in url or "xhslink.com" in url:
        if os.path.exists('cookies.txt'):
            ydl_opts['cookiefile'] = 'cookies.txt'
        else:
            log_hook("⚠️ Warning: cookies.txt missing. RedNote authentication may fail.")

    return ydl_opts


def download_video(url, job_id, quality, progress_hook, log_hook, abort_hook, options=None):
    if not os.path.exists('downloads'):
        os.makedirs('downloads')

    if "rednote.com" in url or "xiaohongshu.com" in url or "xhslink.com" in url:
        url = url.replace("rednote.com", "xiaohongshu.com") \
                 .replace("/search_result/", "/explore/") \
                 .replace("/discovery/item/", "/explore/")

    ydl_opts = build_opts(url, quality, progress_hook, log_hook, abort_hook, options)
    if 'external_downloader' in ydl_opts:
        log_hook("⚡ aria2 fast download: 16 connections for direct files")

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])


def analyze_url(url):
    """Preview a link before downloading: title, thumbnail, duration,
    available heights. Raises on unsupported/private links."""
    if "rednote.com" in url or "xiaohongshu.com" in url or "xhslink.com" in url:
        url = url.replace("rednote.com", "xiaohongshu.com") \
                 .replace("/search_result/", "/explore/") \
                 .replace("/discovery/item/", "/explore/")
    opts = {'quiet': True, 'no_warnings': True, 'noplaylist': True,
            'socket_timeout': 30, 'skip_download': True,
            'http_headers': {'User-Agent': 'Mozilla/5.0'}}
    if ("xiaohongshu.com" in url or "xhslink.com" in url) \
            and os.path.exists('cookies.txt'):
        opts['cookiefile'] = 'cookies.txt'
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if info.get('_type') == 'playlist' and info.get('entries'):
        entries = [e for e in info['entries'] if e]
        first = entries[0] if entries else {}
        return {
            'title': info.get('title') or first.get('title') or 'Playlist',
            'thumbnail': first.get('thumbnail'),
            'duration': None, 'uploader': info.get('uploader'),
            'extractor': info.get('extractor_key'),
            'playlist_count': len(entries), 'heights': [],
        }
    heights = sorted({f.get('height') for f in info.get('formats') or []
                      if f.get('height')}, reverse=True)
    return {
        'title': info.get('title') or 'Untitled',
        'thumbnail': info.get('thumbnail'),
        'duration': info.get('duration'),
        'uploader': info.get('uploader') or info.get('channel'),
        'extractor': info.get('extractor_key'),
        'filesize': info.get('filesize') or info.get('filesize_approx'),
        'is_live': bool(info.get('is_live')),
        'playlist_count': None, 'heights': heights[:8],
    }
