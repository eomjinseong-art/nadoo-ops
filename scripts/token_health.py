"""Weekly token health: Threads expiry (debug_token) and YouTube refresh-token exchange.

Never print or write secret values. Problems are opened as issues (label token-health).
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
import issues  # noqa: E402

KST = timezone(timedelta(hours=9))
WARN_DAYS = 14
THREADS_DEBUG = "https://graph.threads.net/debug_token"
YT_TOKEN = "https://oauth2.googleapis.com/token"

# Required GitHub-pipeline tokens. Optional YouTube channels are checked only if set.
THREADS_REQUIRED = (
    ("THREADS_AVOIR", "AVOIR Threads"),
    ("THREADS_SISTERS", "Threadssis Threads"),
    ("THREADS_COUPLE", "Couple Threads"),
)
YT_REQUIRED_REFRESH = (
    ("YT_COUPLE", "Couple YouTube"),
    ("YT_SISTERS", "Threadssis YouTube"),
    ("YT_MANNA", "Morning Manna YouTube"),
)
YT_OPTIONAL_REFRESH = (
    ("YT_AITOOLS", "ai-tools-site-pipeline YouTube (retired)"),
    ("YT_AVOIR", "AVOIR YouTube"),
    ("YT_HEYSWEET", "heysweeT YouTube"),
    ("YT_NADOO", "Nadoo AI YouTube"),
    ("YT_NADOOLANGS", "Nadoo langs YouTube"),
    ("YT_JAPAN", "Japan Plot Twist YouTube"),
    ("YT_WAITMYBABE", "waitmybabe YouTube"),
    ("YT_NADOOGAME", "Nadoo game YouTube"),
    ("YT_SSEOL", "Sseol YouTube"),
)


def _mask(value: str) -> None:
    if value and os.environ.get("GITHUB_ACTIONS"):
        esc = value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::add-mask::{esc}")


def _env(name: str) -> str:
    return (os.environ.get(name) or "").strip()


def _now() -> datetime:
    return datetime.now(KST)


def _http_json(method: str, url: str, data: bytes | None = None, headers: dict | None = None, timeout: int = 30):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            status = resp.status
    except urllib.error.HTTPError as e:
        raw = e.read() if e.fp else b""
        status = e.code
        try:
            payload = json.loads(raw.decode() or "null")
        except Exception:
            payload = None
        return status, payload
    except Exception as e:
        return 0, {"_client_error": type(e).__name__}
    try:
        payload = json.loads(raw.decode() or "null")
    except Exception:
        payload = None
    return status, payload


def check_threads(label: str, token: str, now: datetime, warn_days: int = WARN_DAYS) -> str | None:
    """Return a problem message, or None if healthy."""
    q = urllib.parse.urlencode({"input_token": token, "access_token": token})
    status, payload = _http_json("GET", f"{THREADS_DEBUG}?{q}")
    if not isinstance(payload, dict):
        return f"{label}: debug_token failed (HTTP {status})."
    err = payload.get("error")
    if isinstance(err, dict):
        typ = err.get("type") or "error"
        code = err.get("code")
        return f"{label}: debug_token error type={typ} code={code} (HTTP {status})."
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    if not isinstance(data, dict):
        return f"{label}: debug_token returned no data (HTTP {status})."
    if data.get("is_valid") is False:
        return f"{label}: token is not valid."
    exp = data.get("expires_at") or data.get("data_access_expires_at")
    if not isinstance(exp, (int, float)) or exp <= 0:
        # Valid but no expiry: treat as ok, note in stdout only.
        print(f"ok: {label} (valid, expiry not reported)")
        return None
    expires = datetime.fromtimestamp(int(exp), KST)
    days = (expires - now).total_seconds() / 86400
    print(f"ok: {label} expires {expires:%Y-%m-%d %H:%M} KST ({days:.1f} days)")
    if days < 0:
        return f"{label}: token expired at {expires:%Y-%m-%d %H:%M} KST."
    if days < warn_days:
        return (
            f"{label}: expires {expires:%Y-%m-%d %H:%M} KST "
            f"({days:.1f} days left, threshold {warn_days})."
        )
    return None


def check_youtube(label: str, client_id: str, client_secret: str, refresh_token: str) -> str | None:
    body = urllib.parse.urlencode(
        {
            "grant_type": "refresh_token",
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
        }
    ).encode()
    status, payload = _http_json(
        "POST",
        YT_TOKEN,
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    if isinstance(payload, dict):
        access = payload.get("access_token")
        if isinstance(access, str) and access:
            _mask(access)
        if payload.get("access_token") and status and 200 <= status < 300:
            print(f"ok: {label} refresh exchange succeeded")
            return None
        err = payload.get("error") or "unknown"
        desc = payload.get("error_description") or ""
        # Do not include descriptions that might echo tokens; keep short labels.
        safe = "".join(ch for ch in str(err) if ch.isalnum() or ch in "_-")[:80] or "unknown"
        return f"{label}: token endpoint failed (HTTP {status}, error={safe})."
    return f"{label}: token endpoint failed (HTTP {status})."


def collect_problems(env_get=_env, now: datetime | None = None, warn_days: int = WARN_DAYS) -> dict[str, str]:
    now = now or _now()
    problems: dict[str, str] = {}

    def add(title: str, body: str) -> None:
        problems[title] = body

    for key, label in THREADS_REQUIRED:
        token = env_get(key)
        if not token:
            add(f"[token-health] missing {key}", f"{label}: set the `{key}` secret on nadoo-ops.")
            continue
        _mask(token)
        msg = check_threads(label, token, now, warn_days)
        if msg:
            add(f"[token-health] {label}", msg)

    client_id = env_get("YT_CLIENT_ID")
    client_secret = env_get("YT_CLIENT_SECRET")
    if client_id:
        _mask(client_id)
    if client_secret:
        _mask(client_secret)

    yt_all = YT_REQUIRED_REFRESH + YT_OPTIONAL_REFRESH
    any_yt = any(env_get(k) for k, _ in yt_all)
    if any_yt or any(env_get(k) for k, _ in YT_REQUIRED_REFRESH):
        if not client_id or not client_secret:
            add(
                "[token-health] missing YT_CLIENT_ID/YT_CLIENT_SECRET",
                "YouTube checks need the shared OAuth client secrets `YT_CLIENT_ID` and `YT_CLIENT_SECRET` on nadoo-ops.",
            )

    for key, label in YT_REQUIRED_REFRESH:
        refresh = env_get(key)
        if not refresh:
            add(f"[token-health] missing {key}", f"{label}: set the `{key}` secret on nadoo-ops.")
            continue
        _mask(refresh)
        if not client_id or not client_secret:
            continue
        msg = check_youtube(label, client_id, client_secret, refresh)
        if msg:
            add(f"[token-health] {label}", msg)

    for key, label in YT_OPTIONAL_REFRESH:
        refresh = env_get(key)
        if not refresh:
            print(f"skip: {label} ({key} not set)")
            continue
        _mask(refresh)
        if not client_id or not client_secret:
            continue
        msg = check_youtube(label, client_id, client_secret, refresh)
        if msg:
            add(f"[token-health] {label}", msg)

    return problems


def main() -> int:
    for name, value in os.environ.items():
        if name.startswith(("THREADS_", "YT_")) and value:
            _mask(value)
    problems = collect_problems()
    print(f"problems: {len(problems)}")
    for title in problems:
        print(" -", title)
        print("  ", problems[title])
    if os.environ.get("DRY"):
        return 1 if problems else 0
    issues.sync("token-health", problems)
    if problems:
        print("::error::token health check failed; see issues with label token-health.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
