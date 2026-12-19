"""Export browser cookies to the Netscape cookies.txt format yt-dlp reads.

The RedNote login window (embedded in the app) collects cookies as the
site sets them; this turns them into cookies.txt. Only RedNote /
Xiaohongshu domains are written, so unrelated cookies never leak into
the file.
"""

import os
import time

REDNOTE_DOMAINS = ("xiaohongshu.com", "rednote.com", "xhslink.com")
# Cookies that prove a real login happened (a1 is set for visitors too,
# web_session is the logged-in session cookie).
LOGIN_COOKIE_NAMES = ("web_session", "a1")


def _is_rednote_domain(domain):
    domain = (domain or "").lstrip(".").lower()
    return any(domain == d or domain.endswith("." + d)
               for d in REDNOTE_DOMAINS)


def cookies_to_netscape(cookies):
    """cookies: iterable of dicts with name/value/domain/path/expires/
    secure/http_only. Returns (text, names_written)."""
    lines = ["# Netscape HTTP Cookie File",
             "# Written by IDM Pro from its built-in RedNote login window."]
    names = []
    seen = set()
    for cookie in cookies:
        name = cookie.get("name") or ""
        value = cookie.get("value") or ""
        domain = (cookie.get("domain") or "").lower()
        if not name or not _is_rednote_domain(domain):
            continue
        key = (domain, cookie.get("path") or "/", name)
        if key in seen:
            continue
        seen.add(key)
        include_subdomains = "TRUE" if domain.startswith(".") else "FALSE"
        path = cookie.get("path") or "/"
        secure = "TRUE" if cookie.get("secure") else "FALSE"
        expires = cookie.get("expires") or 0
        try:
            expires = int(expires)
        except (TypeError, ValueError):
            expires = 0
        if expires <= 0:
            # Session cookie: give it a week so yt-dlp keeps using it.
            expires = int(time.time()) + 7 * 24 * 3600
        prefix = "#HttpOnly_" if cookie.get("http_only") else ""
        lines.append("\t".join([
            prefix + domain, include_subdomains, path, secure,
            str(expires), name, value,
        ]))
        names.append(name)
    return "\n".join(lines) + "\n", names


def save_rednote_cookies(cookies, path):
    """Write cookies.txt. Returns (ok, message)."""
    text, names = cookies_to_netscape(cookies)
    if not names:
        return False, ("No RedNote cookies captured yet. "
                       "Finish logging in first, then save.")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)
    if "web_session" in names:
        return True, "RedNote login saved. You can close this window."
    return True, ("Cookies saved, but no login session cookie was seen. "
                  "If downloads still ask for login, log in again and "
                  "press Save after your profile appears.")
