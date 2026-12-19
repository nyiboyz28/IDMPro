from flask import Flask, request, jsonify, send_from_directory, session, redirect, url_for, render_template_string
import threading
import asyncio
import base64
import os
import time
import sys
import subprocess
import platform
import json
import re
import socket
import urllib.parse
import movie_link_downloader
import telegram_engine
import app_paths
import telegram_qr

# Desktop app: runtime files (session, cookies, jobs, downloads) live
# in the per-user app-data folder, never in Program Files. The engines
# use relative paths, so work from there.
DATA_DIR = app_paths.data_dir()
os.chdir(DATA_DIR)
# Local mode = only this PC. Server mode = other devices on the LAN
# can open the dashboard too (they must log in; this PC never has to).
SERVER_MODE = os.environ.get('IDMPRO_MODE', 'local') == 'server'

app = Flask(__name__, static_folder=os.path.join(app_paths.resource_dir(), 'static'))
_config = app_paths.load_config()
if not _config.get('flask_secret'):
    import secrets as _secrets
    _config['flask_secret'] = _secrets.token_hex(32)
    app_paths.save_config(_config)
app.secret_key = _config['flask_secret']
JOBS_FILE = 'jobs.json'

LOGIN_HTML = """
<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>Login - IDM Pro by Nyiboyz</title>
<style>
body{margin:0;min-height:100vh;display:grid;place-items:center;padding:18px;box-sizing:border-box;
background:radial-gradient(700px 500px at 85% -10%,#2563eb66,transparent),radial-gradient(600px 500px at 0 110%,#05966955,transparent),#0b1020;
color:#f4f7ff;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.card{width:min(440px,100%);background:rgba(21,28,48,.94);border:1px solid rgba(255,255,255,.13);
border-radius:26px;padding:30px;box-shadow:0 28px 70px rgba(0,0,0,.45);box-sizing:border-box}
h1{margin:0;font-size:34px;letter-spacing:-.03em}
.sub{color:#a7b2cc;line-height:1.6}
label{display:block;font-weight:750;color:#a7b2cc;margin:20px 0 8px}
input{width:100%;box-sizing:border-box;background:#111a30;color:#fff;border:1px solid rgba(255,255,255,.16);
border-radius:15px;padding:15px 16px;font-size:16px;outline:none}
input:focus{border-color:#38bdf8;box-shadow:0 0 0 3px rgba(56,189,248,.22)}
button{width:100%;margin-top:18px;border:0;border-radius:16px;padding:16px;font-size:17px;font-weight:850;
color:#fff;background:linear-gradient(90deg,#0284c7,#2563eb 55%,#059669);cursor:pointer}
.error{color:#fb7185;font-weight:800;text-align:center}
.guide{margin-top:24px;color:#cbd5e1;line-height:1.65;font-size:14px}
.guide b.ok{color:#34d399} summary{color:#38bdf8;cursor:pointer;font-weight:800}
.credit{text-align:center;color:#7c8aa8;font-size:12px;margin-top:22px}
</style></head><body><main class="card">
<h1>IDM Pro</h1><p class="sub">by Nyiboyz · Server mode<br>Enter the dashboard password set on the PC.</p>
{% if error %}<p class="error">{{ error }}</p>{% endif %}
<form method="POST" action="/login">
<label for="password">Dashboard password</label>
<input id="password" type="password" name="password" required autocomplete="current-password">
<button type="submit">Unlock Dashboard</button></form>
<div class="guide">
<p><b class="ok">Public Telegram videos need no Telegram login.</b>
Only private videos need a one-time setup, and you can do it later after logging in here.</p>
<details><summary>How to get api_id / api_hash (free, once)</summary>
<ol>
<li>Open <b>my.telegram.org</b>, log in with your phone number (code arrives inside the Telegram app).</li>
<li>Click <b>API development tools</b>.</li>
<li>Create app: title <b>IDM Pro</b>, short name <b>idmpro</b>, platform <b>Desktop</b>.</li>
<li>Copy <b>App api_id</b> and <b>App api_hash</b> (treat api_hash like a password).</li>
<li>After unlocking this dashboard, open <b>Telegram Setup</b>, paste them once, scan the QR code.</li>
</ol></details></div>
<p class="credit">IDM Pro by Nyiboyz · Personal, non-commercial use only</p>
</main></body></html>
"""

def load_jobs():
    if os.path.exists(JOBS_FILE):
        try:
            with open(JOBS_FILE, 'r') as f:
                data = json.load(f)
                for jid, job in data.items():
                    if job['status'] in ['starting', 'downloading', 'queued']:
                        job['status'] = 'paused'
                        job['speed'] = 'N/A'
                        job['eta'] = 'N/A'
                        job['logs'].append("⚠️ Server restarted. Download safely paused.")
                    job['cancel'] = False
                return data
        except Exception: pass
    return {}

def save_jobs():
    try:
        with open(JOBS_FILE, 'w') as f: json.dump(jobs, f)
    except Exception: pass

jobs = load_jobs()

# Running every queued job at once splits the bandwidth so each one
# crawls. Run a few at full speed instead; the rest wait as 'queued'.
DEFAULT_SETTINGS = {
    'max_concurrent': 3,
    'speed_limit_kbps': 0,      # 0 = unlimited
    'subtitles': False,
    'playlist': False,
    'thumbnail': False,
    'quality': 'best',
}

def load_settings():
    config = app_paths.load_config()
    settings = dict(DEFAULT_SETTINGS)
    saved = config.get('settings') or {}
    for key in DEFAULT_SETTINGS:
        if key in saved:
            settings[key] = saved[key]
    try:
        settings['max_concurrent'] = min(8, max(1, int(settings['max_concurrent'])))
    except (TypeError, ValueError):
        settings['max_concurrent'] = 3
    try:
        settings['speed_limit_kbps'] = max(0, int(settings['speed_limit_kbps']))
    except (TypeError, ValueError):
        settings['speed_limit_kbps'] = 0
    return settings

def save_settings(settings):
    config = app_paths.load_config()
    config['settings'] = settings
    app_paths.save_config(config)

SETTINGS = load_settings()
try:
    _env_max = int(os.environ.get('MAX_CONCURRENT_DOWNLOADS', '0'))
    if _env_max > 0:
        SETTINGS['max_concurrent'] = min(8, _env_max)
except ValueError:
    pass

class _SlotManager:
    """Download concurrency that can change live from Settings."""
    def __init__(self):
        self._cond = threading.Condition()
        self._running = 0
    def acquire(self):
        with self._cond:
            while self._running >= SETTINGS['max_concurrent']:
                self._cond.wait(timeout=1)
            self._running += 1
    def release(self):
        with self._cond:
            self._running = max(0, self._running - 1)
            self._cond.notify_all()
    def wake(self):
        with self._cond:
            self._cond.notify_all()
    def __enter__(self):
        self.acquire(); return self
    def __exit__(self, *exc):
        self.release()

_download_slots = _SlotManager()
_active_jobs = set()
_active_lock = threading.Lock()

def _source_of(url):
    host = urllib.parse.urlparse(url).netloc.lower()
    if 't.me' in host or 'telegram' in host: return 'Telegram'
    if 'xiaohongshu' in host or 'xhslink' in host or 'rednote' in host: return 'RedNote'
    if 'youtube' in host or 'youtu.be' in host: return 'YouTube'
    if 'tiktok' in host: return 'TikTok'
    if 'facebook' in host or 'fb.watch' in host: return 'Facebook'
    if 'instagram' in host: return 'Instagram'
    return host.replace('www.', '') or 'Direct link'

@app.before_request
def require_login():
    # The app window on this PC is always trusted. In server mode,
    # other devices on the network must log in with the password set
    # at first start.
    if request.remote_addr in ('127.0.0.1', '::1'):
        return None
    if not session.get('logged_in') and request.endpoint not in ['login']:
        if request.path.startswith('/api/'): return jsonify({"error": "Unauthorized"}), 401
        return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        if app_paths.check_server_password(app_paths.load_config(), request.form.get('password') or ''):
            session['logged_in'] = True
            return redirect(url_for('index'))
        return render_template_string(LOGIN_HTML, error="Invalid Password")
    return render_template_string(LOGIN_HTML)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/<path:path>')
def serve_static_files(path):
    return send_from_directory(app.static_folder, path)

@app.route('/play/<filename>')
def play_video(filename):
    return send_from_directory('downloads', filename)

@app.route('/api/telegram_status', methods=['GET'])
def telegram_status():
    configured = telegram_qr.load_api_credentials(DATA_DIR) is not None
    session = os.path.exists(os.path.join(DATA_DIR, 'telegram_session.session'))
    return jsonify({
        'configured': configured,
        'session_exists': session,
        'public_without_login': True,
    })

@app.route('/telegram-setup')
def telegram_setup_page():
    """Setup guide + QR login inside the server-mode web page, so a
    phone/other PC on the LAN can set up Telegram without touching
    the app window. Login rules are the same as the dashboard:
    this PC is trusted, LAN devices must log in first."""
    return send_from_directory(app.static_folder, 'telegram-setup.html')

_telegram_setup = {
    'running': False, 'status': '', 'qr_png_base64': '',
    'need_password': False, 'done': False, 'error': '', 'name': '',
    'cancelled': False, 'password': None,
}
_telegram_setup_lock = threading.Lock()
_telegram_password_event = threading.Event()

def _telegram_setup_snapshot():
    with _telegram_setup_lock:
        return {k: _telegram_setup[k] for k in
                ('running', 'status', 'qr_png_base64', 'need_password',
                 'done', 'error', 'name')}

@app.route('/api/telegram_setup/status', methods=['GET'])
def telegram_setup_status():
    return jsonify(_telegram_setup_snapshot())

@app.route('/api/telegram_setup/start', methods=['POST'])
def telegram_setup_start():
    data = request.get_json(silent=True) or {}
    api_id_text = str(data.get('api_id') or '').strip()
    api_hash = str(data.get('api_hash') or '').strip()
    if api_id_text or api_hash:
        if not api_id_text.isdigit() or len(api_hash) < 10:
            return jsonify({'error': 'Enter a numeric api_id and the full api_hash, or leave both empty if already saved.'}), 400
        telegram_qr.save_api_credentials(DATA_DIR, int(api_id_text), api_hash)
    credentials = telegram_qr.load_api_credentials(DATA_DIR)
    if not credentials:
        return jsonify({'error': 'No api_id/api_hash yet. Follow the guide above to get them free from my.telegram.org/apps, then paste them here. Public videos work without this - you can set it up later.'}), 400
    with _telegram_setup_lock:
        if _telegram_setup['running']:
            return jsonify({'error': 'Telegram setup is already running.'}), 409
        _telegram_setup.update({
            'running': True, 'status': 'Starting Telegram QR login...',
            'qr_png_base64': '', 'need_password': False, 'done': False,
            'error': '', 'name': '', 'cancelled': False, 'password': None,
        })
    _telegram_password_event.clear()
    api_id, saved_hash = credentials

    def on_qr(url):
        png = telegram_qr.qr_png_bytes(url)
        with _telegram_setup_lock:
            _telegram_setup['qr_png_base64'] = base64.b64encode(png).decode()

    def on_status(text):
        with _telegram_setup_lock:
            _telegram_setup['status'] = text

    def ask_password():
        with _telegram_setup_lock:
            _telegram_setup['need_password'] = True
            _telegram_setup['status'] = 'QR accepted. Enter your Telegram two-step verification password.'
        _telegram_password_event.wait()
        with _telegram_setup_lock:
            _telegram_setup['need_password'] = False
            return _telegram_setup['password']

    def run_setup():
        try:
            name = asyncio.run(telegram_qr.qr_login(
                DATA_DIR, api_id, saved_hash,
                on_qr=on_qr, on_status=on_status,
                ask_password=ask_password,
                is_cancelled=lambda: _telegram_setup['cancelled']))
            with _telegram_setup_lock:
                _telegram_setup.update({'done': True, 'name': name,
                                        'status': 'Telegram login successful.'})
        except asyncio.CancelledError:
            with _telegram_setup_lock:
                _telegram_setup['error'] = 'Telegram setup cancelled. You can set it up later - public videos still work.'
        except Exception as exc:
            with _telegram_setup_lock:
                _telegram_setup['error'] = f'{type(exc).__name__}: {exc}'
        finally:
            with _telegram_setup_lock:
                _telegram_setup['running'] = False
                _telegram_setup['need_password'] = False
                _telegram_setup['password'] = None

    threading.Thread(target=run_setup, daemon=True).start()
    return jsonify({'status': 'started'})

@app.route('/api/telegram_setup/password', methods=['POST'])
def telegram_setup_password():
    data = request.get_json(silent=True) or {}
    with _telegram_setup_lock:
        _telegram_setup['password'] = data.get('password') or None
    _telegram_password_event.set()
    return jsonify({'status': 'ok'})

@app.route('/api/telegram_setup/cancel', methods=['POST'])
def telegram_setup_cancel():
    with _telegram_setup_lock:
        _telegram_setup['cancelled'] = True
        _telegram_setup['password'] = None
    _telegram_password_event.set()
    return jsonify({'status': 'cancelling'})

@app.route('/api/settings', methods=['GET', 'POST'])
def settings_endpoint():
    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        for key in DEFAULT_SETTINGS:
            if key in data:
                SETTINGS[key] = data[key]
        cleaned = load_settings()
        cleaned.update({k: SETTINGS[k] for k in DEFAULT_SETTINGS})
        SETTINGS.update(cleaned)
        # re-validate numbers through load path
        save_settings(SETTINGS)
        SETTINGS.update(load_settings())
        _download_slots.wake()
    return jsonify({'settings': SETTINGS, 'server_mode': SERVER_MODE})

@app.route('/api/analyze', methods=['POST'])
def analyze_endpoint():
    data = request.get_json(silent=True) or {}
    url = str(data.get('url') or '').strip()
    if not url.lower().startswith(('http://', 'https://')):
        return jsonify({'error': 'Paste a full http(s) link first.'}), 400
    if 't.me/' in url:
        public = 't.me/c/' not in url
        return jsonify({
            'title': 'Telegram video', 'thumbnail': None, 'duration': None,
            'uploader': None, 'extractor': 'Telegram', 'heights': [],
            'playlist_count': None,
            'note': ('Public Telegram video - downloads without login.'
                     if public else
                     'Private Telegram video - needs Telegram setup '
                     '(public videos work without it).'),
        })
    try:
        info = movie_link_downloader.analyze_url(url)
    except Exception as exc:
        return jsonify({'error': f'Could not read this link: {exc}'[:300]}), 400
    info['note'] = None
    return jsonify(info)

@app.route('/api/server_info', methods=['GET'])
def server_info():
    lan_url = None
    qr_base64 = None
    if SERVER_MODE:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.connect(('8.8.8.8', 80))
            ip = sock.getsockname()[0]
            sock.close()
        except OSError:
            ip = socket.gethostbyname(socket.gethostname())
        lan_url = f'http://{ip}:5000'
        try:
            qr_base64 = base64.b64encode(
                telegram_qr.qr_png_bytes(lan_url)).decode()
        except Exception:
            qr_base64 = None
    return jsonify({'server_mode': SERVER_MODE, 'lan_url': lan_url,
                    'qr_png_base64': qr_base64})

@app.route('/api/retry/<job_id>', methods=['POST'])
def retry_job(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    with _active_lock:
        if job_id in _active_jobs:
            return jsonify({'status': 'already running'})
    job['cancel'] = False
    job['status'] = 'queued'
    job['percent'] = '0%'
    job['logs'].append('↻ Retrying download...')
    threading.Thread(target=process_download,
                     args=(job['url'], job_id, job.get('quality', 'best')),
                     daemon=True).start()
    save_jobs()
    return jsonify({'status': 'retrying'})

@app.route('/api/clear_finished', methods=['POST'])
def clear_finished():
    removed = [jid for jid, job in list(jobs.items())
               if job.get('status') in ('finished', 'error', 'cancelled')]
    for jid in removed:
        del jobs[jid]
    save_jobs()
    return jsonify({'removed': len(removed)})

@app.route('/download-file/<path:filename>')
def download_file(filename):
    return send_from_directory('downloads', os.path.basename(filename),
                               as_attachment=True)

@app.route('/api/download', methods=['POST'])
def start_download():
    payload = request.get_json(silent=True) or {}
    urls = payload.get('urls', [])
    quality = payload.get('quality') or SETTINGS.get('quality', 'best')
    options = {
        'subtitles': bool(payload.get('subtitles', SETTINGS.get('subtitles'))),
        'playlist': bool(payload.get('playlist', SETTINGS.get('playlist'))),
        'thumbnail': bool(payload.get('thumbnail', SETTINGS.get('thumbnail'))),
        'speed_limit_kbps': SETTINGS.get('speed_limit_kbps', 0),
    }
    if not urls: return jsonify({"error": "No URLs"}), 400
    
    job_ids = []
    for url in urls:
        url = url.strip()
        if not url: continue
        job_id = str(int(time.time() * 1000))
        time.sleep(0.002) # Prevent ID collision in fast batch loops
        
        jobs[job_id] = {'url': url, 'quality': quality, 'options': options,
                        'source': _source_of(url), 'created': time.time(),
                        'status': 'queued', 'title': 'Initializing...',
                        'percent': '0%', 'speed': 'N/A', 'eta': 'N/A',
                        'logs': [], 'cancel': False}
        job_ids.append(job_id)
        threading.Thread(target=process_download, args=(url, job_id, quality), daemon=True).start()
        
    save_jobs()
    return jsonify({"job_ids": job_ids})

@app.route('/api/status', methods=['GET'])
def get_status():
    if not os.path.exists('downloads'): os.makedirs('downloads')
    files = []
    total_bytes = 0
    for f in os.listdir('downloads'):
        if f.endswith(('.part', '.ytdl', '.aria2', '.part.json')) or '.f' in f:
            continue
        filepath = os.path.join('downloads', f)
        if not os.path.isfile(filepath):
            continue
        stat = os.stat(filepath)
        total_bytes += stat.st_size
        size_mb = stat.st_size / (1024 * 1024)
        files.append({
            'name': f, 'size': f"{size_mb:.1f} MB",
            'size_bytes': stat.st_size, 'modified': stat.st_mtime,
            'ext': os.path.splitext(f)[1].lstrip('.').lower(),
        })
    files.sort(key=lambda item: item['modified'], reverse=True)
    counts = {}
    for job in jobs.values():
        counts[job.get('status', 'unknown')] = counts.get(job.get('status', 'unknown'), 0) + 1
    stats = {
        'active': sum(counts.get(k, 0) for k in ('downloading', 'starting')),
        'queued': counts.get('queued', 0),
        'finished': counts.get('finished', 0),
        'error': counts.get('error', 0),
        'paused': counts.get('paused', 0),
        'files': len(files),
        'total_bytes': total_bytes,
        'server_mode': SERVER_MODE,
    }
    return jsonify({"jobs": jobs, "files": files, "stats": stats})

@app.route('/api/pause/<job_id>', methods=['POST'])
def pause_job(job_id):
    if job_id in jobs:
        jobs[job_id]['cancel'] = True
        jobs[job_id]['status'] = 'paused'
        save_jobs()
    return jsonify({"status": "paused"})

@app.route('/api/resume/<job_id>', methods=['POST'])
def resume_job(job_id):
    if job_id in jobs:
        jobs[job_id]['cancel'] = False
        jobs[job_id]['logs'].append("▶ Resuming download...")
        with _active_lock:
            already_active = job_id in _active_jobs
        if already_active:
            # Its thread is queued or still stopping; clearing the
            # cancel flag lets that same thread carry on.
            jobs[job_id]['status'] = 'starting'
        else:
            jobs[job_id]['status'] = 'queued'
            threading.Thread(target=process_download, args=(jobs[job_id]['url'], job_id, jobs[job_id].get('quality', 'best')), daemon=True).start()
        save_jobs()
    return jsonify({"status": "resumed"})

@app.route('/api/cancel/<job_id>', methods=['POST'])
def cancel_job(job_id):
    if job_id in jobs:
        jobs[job_id]['cancel'] = True
        title = jobs[job_id].get('title', '')
        if title and title != 'Initializing...':
            if os.path.exists('downloads'):
                for f in os.listdir('downloads'):
                    if f.endswith(('.part', '.part.json', '.aria2')) and (title in f or job_id in f):
                        try: os.remove(os.path.join('downloads', f))
                        except: pass
        del jobs[job_id]
        save_jobs()
    return jsonify({"status": "cancelled"})

@app.route('/api/rename', methods=['POST'])
def rename_file():
    old_name = request.json.get('old_name')
    new_name = request.json.get('new_name')
    old_ext = os.path.splitext(old_name)[1]
    if old_ext and not new_name.lower().endswith(old_ext.lower()):
        new_name += old_ext
    old_path = os.path.join('downloads', old_name)
    new_path = os.path.join('downloads', new_name)
    if os.path.exists(old_path): os.rename(old_path, new_path)
    return jsonify({"status": "renamed"})

@app.route('/api/open_folder', methods=['POST'])
def open_folder():
    path = os.path.abspath('downloads')
    if not os.path.exists(path): os.makedirs(path)
    if platform.system() == "Windows": os.startfile(path)
    elif platform.system() == "Darwin": subprocess.Popen(["open", path])
    else: subprocess.Popen(["xdg-open", path])
    return jsonify({"status": "opened"})

@app.route('/api/delete', methods=['POST'])
def delete_file():
    filename = request.json.get('filename')
    safe_path = os.path.join('downloads', os.path.basename(filename))
    if os.path.exists(safe_path): os.remove(safe_path)
    return jsonify({"status": "deleted"})

def process_download(url, job_id, quality):
    with _active_lock:
        _active_jobs.add(job_id)
    try:
        with _download_slots:
            if job_id not in jobs:
                return
            if jobs[job_id].get('cancel'):
                if jobs[job_id]['status'] == 'queued':
                    jobs[job_id]['status'] = 'paused'
                    save_jobs()
                return
            _process_download_inner(url, job_id, quality)
    finally:
        with _active_lock:
            _active_jobs.discard(job_id)

def _process_download_inner(url, job_id, quality):
    ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
    
    def progress_hook(d):
        if job_id not in jobs: raise KeyboardInterrupt("Aborted")
        if jobs[job_id].get('cancel'): raise KeyboardInterrupt("Aborted")
        if d['status'] == 'downloading':
            jobs[job_id]['status'] = 'downloading'
            raw_percent = str(d.get('_percent_str', '0%'))
            match = re.search(r'([0-9.]+)%', raw_percent)
            jobs[job_id]['percent'] = match.group(0) if match else '0%'
            jobs[job_id]['speed'] = ansi_escape.sub('', str(d.get('_speed_str', 'N/A'))).strip().replace('~', '')
            jobs[job_id]['eta'] = ansi_escape.sub('', str(d.get('_eta_str', 'N/A'))).strip().replace('~', '')
            if 'filename' in d: jobs[job_id]['title'] = os.path.basename(d['filename']).rsplit('.', 1)[0]
                
    def log_hook(msg):
        if job_id in jobs:
            clean_msg = ansi_escape.sub('', msg)
            if jobs[job_id]['logs'] and jobs[job_id]['logs'][-1] == clean_msg:
                return
            jobs[job_id]['logs'].append(clean_msg)
            if len(jobs[job_id]['logs']) > 30: jobs[job_id]['logs'].pop(0)

    def abort_hook(d):
        if jobs.get(job_id, {}).get('cancel'): raise KeyboardInterrupt("Aborted")

    try:
        if "t.me/" in url:
            telegram_engine.download_video(url, job_id, progress_hook, log_hook, abort_hook)
        else:
            options = dict(jobs[job_id].get('options') or {})
            options['speed_limit_kbps'] = SETTINGS.get('speed_limit_kbps', 0)
            movie_link_downloader.download_video(url, job_id, quality, progress_hook, log_hook, abort_hook, options)
            
        if job_id in jobs:
            jobs[job_id]['status'] = 'finished'
            save_jobs()
    except Exception as e:
        if job_id in jobs:
            if jobs[job_id]['status'] != 'paused':
                jobs[job_id]['status'] = 'error'
                # Keep the .part file: Resume continues from it
                # instead of downloading everything again.
                jobs[job_id]['logs'].append(f"❌ {type(e).__name__}: {e}"[:300])
            save_jobs()

if __name__ == "__main__":
    host_ip = '0.0.0.0' if ('--network' in sys.argv or SERVER_MODE) else '127.0.0.1'
    app.run(host=host_ip, port=5000, debug=False, threaded=True)