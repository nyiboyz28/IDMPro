"""Fast Telegram downloader.

The old version used Telethon's ``download_media``: one connection,
requesting one 512 KB part at a time and waiting for it before asking
for the next. On a high-latency connection that leaves most of the
bandwidth idle, and Telegram also throttles a single connection.

This version downloads many parts at the same time, each on its own
MTProto connection (the same technique FastTelethon uses), writes each
part at its correct offset in a ``.part`` file, and remembers which
parts are done in a small ``.part.json`` file so Pause/Resume and
server restarts continue where they left off instead of starting over.

Small files, and files Telegram serves through its CDN, still use the
original single-stream ``download_media`` path.
"""

import asyncio
import copy
import json
import os
import re
import time
from collections import deque

from telethon import TelegramClient, errors, utils
from telethon.network import MTProtoSender
from telethon.tl import functions, types

import public_telegram

try:
    from telethon.tl.alltlobjects import LAYER
except Exception:  # pragma: no cover - very old Telethon
    LAYER = None

CONFIG_FILE = 'tg_config.json'
SESSION_NAME = 'telegram_session'

PART_SIZE = 512 * 1024            # largest part Telegram accepts here
MIN_PARALLEL_SIZE = 4 * 1024 * 1024
MAX_PART_ATTEMPTS = 6


class _FallbackToSingle(Exception):
    """Parallel download cannot be used; use download_media instead."""


class _Cancelled(Exception):
    pass


class TelegramSetupNeeded(RuntimeError):
    """No usable Telegram login yet. Public posts can still download
    without login; private ones need api_id/api_hash + QR setup."""


def parse_telegram_link(url):
    """Return (chat_id, message_id) for public/private/topic links."""
    match = re.search(r't\.me/(c/)?([A-Za-z0-9_]+)/(\d+)(?:/(\d+))?', url)
    if not match:
        return None
    is_private, chat, first, second = match.groups()
    # t.me/c/<chat>/<topic>/<msg> and t.me/<name>/<topic>/<msg>:
    # the message id is the last number.
    msg_id = int(second) if second else int(first)
    if is_private or chat.isdigit():
        chat_id = int(f"-100{chat}")
    else:
        chat_id = chat
    return chat_id, msg_id


def _worker_count(total, part_count):
    try:
        configured = int(os.environ.get('TG_DOWNLOAD_WORKERS', '0'))
    except ValueError:
        configured = 0
    if configured > 0:
        workers = configured
    elif total >= 100 * 1024 * 1024:
        workers = 12
    elif total >= 20 * 1024 * 1024:
        workers = 8
    else:
        workers = 4
    return max(1, min(workers, 16, part_count))


class _Progress:
    """Throttled progress with a rolling (last 5s) speed, not an average."""

    def __init__(self, total, filename, progress_hook, cancel_check):
        self.total = total
        self.filename = filename
        self.progress_hook = progress_hook
        self.cancel_check = cancel_check
        self.samples = deque()
        self.last_emit = 0.0

    def update(self, completed, force=False):
        now = time.monotonic()
        self.samples.append((now, completed))
        while len(self.samples) > 2 and now - self.samples[0][0] > 5:
            self.samples.popleft()
        if not force and now - self.last_emit < 0.25:
            return
        self.last_emit = now

        if len(self.samples) >= 2:
            t0, b0 = self.samples[0]
            speed = (completed - b0) / (now - t0) if now > t0 else 0
        else:
            speed = 0
        eta = (self.total - completed) / speed if speed > 0 else 0
        eta = int(eta)
        if eta >= 3600:
            eta_str = f"{eta // 3600}:{(eta % 3600) // 60:02d}:{eta % 60:02d}"
        else:
            eta_str = f"{eta // 60:02d}:{eta % 60:02d}"

        try:
            self.progress_hook({
                'status': 'downloading',
                '_percent_str': f"{(completed / self.total) * 100:.1f}%" if self.total else "0%",
                '_speed_str': f"{speed / 1024 / 1024:.2f} MiB/s",
                '_eta_str': eta_str,
                'filename': self.filename,
            })
        except KeyboardInterrupt:
            raise _Cancelled()


async def _make_sender(client, dc_id):
    """Create one extra MTProto connection to the file's data centre."""
    if dc_id and dc_id != client.session.dc_id:
        # File lives in another DC: export our authorization to a brand
        # new sender. (Telethon's _borrow_exported_sender caches and
        # returns the SAME sender every time, which would not give us
        # parallel connections, so create our own like it does.)
        if LAYER is None or not hasattr(client, '_init_request'):
            return await client._create_exported_sender(dc_id)
        dc = await client._get_dc(dc_id)
        sender = MTProtoSender(None, loggers=client._log)
        try:
            await sender.connect(client._connection(
                dc.ip_address, dc.port, dc.id,
                loggers=client._log,
                proxy=getattr(client, '_proxy', None),
                local_addr=getattr(client, '_local_addr', None),
            ))
            auth = await client(functions.auth.ExportAuthorizationRequest(dc_id))
            init = copy.deepcopy(client._init_request)
            init.query = functions.auth.ImportAuthorizationRequest(
                id=auth.id, bytes=auth.bytes)
            await sender.send(functions.InvokeWithLayerRequest(LAYER, init))
        except BaseException:
            try:
                await sender.disconnect()
            except Exception:
                pass
            raise
        return sender

    # File lives in our own DC: extra connections can reuse the
    # existing auth key (this is what FastTelethon does).
    sender = MTProtoSender(
        client.session.auth_key,
        loggers=client._log,
        retries=getattr(client, '_connection_retries', 5),
        delay=getattr(client, '_retry_delay', 1),
        auto_reconnect=True,
        connect_timeout=getattr(client, '_timeout', 10),
    )
    await sender.connect(client._connection(
        client.session.server_address,
        client.session.port,
        client.session.dc_id,
        loggers=client._log,
        proxy=getattr(client, '_proxy', None),
        local_addr=getattr(client, '_local_addr', None),
    ))
    return sender


def _expected_len(index, total):
    return min(PART_SIZE, total - index * PART_SIZE)


def _save_state(state_path, url, total, done):
    tmp = state_path + '.tmp'
    with open(tmp, 'w') as f:
        json.dump({
            'url': url,
            'total': total,
            'part_size': PART_SIZE,
            'done': sorted(done),
        }, f)
    os.replace(tmp, state_path)


def _load_state(state_path, part_path, url, total, part_count):
    """Return (done_set, completed_bytes) if a usable resume state exists."""
    try:
        if os.path.getsize(part_path) != total:
            return set(), 0
        with open(state_path) as f:
            state = json.load(f)
        if (state.get('url') != url or state.get('total') != total
                or state.get('part_size') != PART_SIZE):
            return set(), 0
        done = {i for i in state.get('done', [])
                if isinstance(i, int) and 0 <= i < part_count}
        completed = sum(_expected_len(i, total) for i in done)
        return done, completed
    except Exception:
        return set(), 0


async def _parallel_download(client, chat_id, msg_id, location, dc_id,
                             total, final_path, url,
                             progress_hook, log_hook, cancel_check):
    part_path = final_path + '.part'
    state_path = part_path + '.json'
    part_count = (total + PART_SIZE - 1) // PART_SIZE

    done, completed = _load_state(state_path, part_path, url, total, part_count)
    resuming = bool(done)
    fh = open(part_path, 'r+b' if resuming else 'w+b')
    if not resuming:
        fh.truncate(total)  # pre-allocate; parts are written at offsets

    pending = deque(i for i in range(part_count) if i not in done)
    progress = _Progress(total, final_path, progress_hook, cancel_check)
    refresh_lock = asyncio.Lock()
    last_state_save = [0.0]

    async def refresh_location():
        # File references expire on long downloads; fetch a fresh one.
        async with refresh_lock:
            msg = await client.get_messages(chat_id, ids=msg_id)
            if msg and msg.media:
                _, new_location = utils.get_input_location(msg.media)
                if hasattr(location, 'file_reference') and \
                        hasattr(new_location, 'file_reference'):
                    location.file_reference = new_location.file_reference

    async def fetch_part(sender, index):
        offset = index * PART_SIZE
        expected = _expected_len(index, total)
        attempt = 0
        while True:
            if cancel_check():
                raise _Cancelled()
            try:
                result = await client._call(
                    sender,
                    functions.upload.GetFileRequest(
                        location, offset=offset, limit=PART_SIZE))
            except errors.FloodWaitError as e:
                if e.seconds > 300:
                    raise
                log_hook(f"⏳ Telegram flood wait: pausing {e.seconds}s...")
                await asyncio.sleep(e.seconds + 1)
                continue
            except (errors.FileReferenceExpiredError,
                    errors.FilerefUpgradeNeededError):
                attempt += 1
                if attempt > MAX_PART_ATTEMPTS:
                    raise
                await refresh_location()
                continue
            except (errors.FileMigrateError, errors.DcIdInvalidError):
                raise _FallbackToSingle()
            except (errors.TimedOutError, ConnectionError,
                    asyncio.TimeoutError, OSError):
                attempt += 1
                if attempt > MAX_PART_ATTEMPTS:
                    raise
                await asyncio.sleep(min(0.5 * 2 ** (attempt - 1), 8))
                continue

            if isinstance(result, types.upload.FileCdnRedirect):
                raise _FallbackToSingle()
            data = result.bytes
            if len(data) >= expected:
                return data[:expected]
            # Short read: retry the part rather than writing a hole.
            attempt += 1
            if attempt > MAX_PART_ATTEMPTS:
                raise IOError(f"Telegram sent a short part at {offset}")
            await asyncio.sleep(min(0.5 * 2 ** (attempt - 1), 8))

    async def worker(sender):
        nonlocal completed
        while True:
            if cancel_check():
                raise _Cancelled()
            try:
                index = pending.popleft()
            except IndexError:
                return
            data = await fetch_part(sender, index)
            # No await between seek and write, so workers cannot
            # interleave inside one part.
            fh.seek(index * PART_SIZE)
            fh.write(data)
            done.add(index)
            completed += len(data)
            progress.update(completed)
            now = time.monotonic()
            if now - last_state_save[0] > 2:
                last_state_save[0] = now
                fh.flush()
                _save_state(state_path, url, total, done)

    senders = []
    try:
        if pending:
            wanted = _worker_count(total, len(pending))
            results = await asyncio.gather(
                *(_make_sender(client, dc_id) for _ in range(wanted)),
                return_exceptions=True)
            senders = [s for s in results if not isinstance(s, BaseException)]
            if not senders:
                raise _FallbackToSingle()
            note = f" (resuming, {len(done)}/{part_count} parts already done)" if resuming else ""
            log_hook(f"⚡ Fast Telegram download: {len(senders)} connections "
                     f"× 512 KB parts{note}")
            progress.update(completed, force=True)
            tasks = [asyncio.create_task(worker(s)) for s in senders]
            try:
                await asyncio.gather(*tasks)
            except BaseException:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                fh.flush()
                _save_state(state_path, url, total, done)
                raise
    finally:
        fh.close()
        if senders:
            await asyncio.gather(
                *(s.disconnect() for s in senders), return_exceptions=True)

    if completed != total:
        _save_state(state_path, url, total, done)
        raise IOError(f"Incomplete download: {completed}/{total} bytes")

    os.replace(part_path, final_path)
    try:
        os.remove(state_path)
    except OSError:
        pass
    progress.update(total, force=True)


async def _single_download(client, message, final_path, total,
                           progress_hook, log_hook, cancel_check):
    # Remove any parallel-download leftovers so they cannot confuse a
    # later resume.
    for leftover in (final_path + '.part', final_path + '.part.json'):
        try:
            os.remove(leftover)
        except OSError:
            pass

    progress = _Progress(total or 0, final_path, progress_hook, cancel_check)

    async def progress_callback(current, total_bytes):
        if cancel_check():
            raise _Cancelled()
        if total_bytes and not progress.total:
            progress.total = total_bytes
        progress.update(current)

    log_hook("📥 Starting Telegram download...")
    await client.download_media(message, final_path,
                                progress_callback=progress_callback)


async def _download_telegram(url, job_id, progress_hook, log_hook, cancel_check):
    if not os.path.exists(CONFIG_FILE):
        raise TelegramSetupNeeded("Telegram login is not set up yet")

    try:
        with open(CONFIG_FILE, 'r') as f:
            config = json.load(f)
        int(config['api_id']); str(config['api_hash'])
    except Exception:
        raise TelegramSetupNeeded("Telegram api_id/api_hash are missing or invalid")

    client = TelegramClient(
        SESSION_NAME, config['api_id'], config['api_hash'],
        connection_retries=5, request_retries=5, retry_delay=1,
        flood_sleep_threshold=120,
    )
    try:
        await client.connect()
        if not await client.is_user_authorized():
            raise TelegramSetupNeeded("Telegram session expired or not logged in")
        log_hook("✅ Telegram session authenticated.")

        parsed = parse_telegram_link(url)
        if not parsed:
            log_hook("❌ Invalid Telegram link format.")
            raise RuntimeError("Invalid Telegram link format")
        chat_id, msg_id = parsed

        log_hook(f"🔍 Fetching message {msg_id}...")
        message = await client.get_messages(chat_id, ids=msg_id)
        if not message or not message.media:
            log_hook("❌ No video/media found in this specific message.")
            raise RuntimeError("No media found in that message")

        os.makedirs('downloads', exist_ok=True)
        total = message.file.size if message.file else None
        ext = (message.file.ext if message.file else None) or '.mp4'
        if not re.fullmatch(r'\.[A-Za-z0-9]{1,8}', ext):
            ext = '.mp4'
        final_path = f"downloads/{job_id}_telegram_media{ext}"

        if total and total >= MIN_PARALLEL_SIZE:
            try:
                dc_id, location = utils.get_input_location(message.media)
                await _parallel_download(
                    client, chat_id, msg_id, location, dc_id, total,
                    final_path, url, progress_hook, log_hook, cancel_check)
            except _FallbackToSingle:
                log_hook("ℹ️ Parallel download not available for this file, "
                         "using normal download...")
                await _single_download(client, message, final_path, total,
                                       progress_hook, log_hook, cancel_check)
        else:
            await _single_download(client, message, final_path, total,
                                   progress_hook, log_hook, cancel_check)
        log_hook("✅ Telegram download complete.")
    except _Cancelled:
        raise KeyboardInterrupt("Aborted")
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass


def download_video(url, job_id, progress_hook, log_hook, abort_hook):
    def cancel_check():
        try:
            abort_hook({})
            return False
        except KeyboardInterrupt:
            return True

    try:
        asyncio.run(_download_telegram(url, job_id, progress_hook,
                                       log_hook, cancel_check))
    except TelegramSetupNeeded as setup_error:
        # Login is optional: public channel videos download without
        # any account. Only private/restricted/large videos need
        # api_id/api_hash + QR login, which the user can set up later.
        log_hook(f"ℹ️ {setup_error}. Trying public download without login...")
        try:
            public_telegram.download_public(
                url, job_id, progress_hook, log_hook, cancel_check)
        except public_telegram.PublicUnavailable as public_error:
            log_hook(f"❌ {public_error}")
            log_hook("🔑 To download private Telegram videos: press "
                     "'Telegram Login (QR)' in the app. It explains "
                     "how to get a free api_id/api_hash from "
                     "my.telegram.org/apps, then you scan a QR code. "
                     "You can set this up later - public videos and "
                     "other links work without it.")
            raise RuntimeError(
                "Telegram login setup needed for this video "
                "(public download not available)")
