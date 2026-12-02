"""Re-enable inactive scheduled workflows and touch .keepalive/timestamp on listed public repos.

Uses GH_KEEPALIVE_PAT (or GH_PAT). Repos the token cannot write are reported, not failed silently
if none were reachable. Never prints token values.
"""
from __future__ import annotations

import base64
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIST = ROOT / "keepalive-repos.json"
API = "https://api.github.com"


def _mask(v: str) -> None:
    if v and os.environ.get("GITHUB_ACTIONS"):
        print("::add-mask::" + v.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A"))


def _req(method: str, path: str, token: str, body: dict | None = None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "nadoo-ops-keepalive",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw.decode() or "null")
    except urllib.error.HTTPError as e:
        raw = e.read() if e.fp else b""
        try:
            payload = json.loads(raw.decode() or "null")
        except Exception:
            payload = None
        return e.code, payload


def main() -> int:
    token = (os.environ.get("GH_KEEPALIVE_PAT") or os.environ.get("GH_PAT") or "").strip()
    _mask(token)
    if not token:
        print("skip: GH_KEEPALIVE_PAT / GH_PAT not set; only this repo's self-keepalive commit will run.")
        return 0
    repos = json.loads(LIST.read_text(encoding="utf-8")).get("repos") or []
    self = os.environ.get("GITHUB_REPOSITORY") or "eomjinseong-art/nadoo-ops"
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    content_b64 = base64.b64encode((stamp + "\n").encode()).decode()
    failed = []
    ok = 0
    for repo in repos:
        if repo == self:
            continue
        # enable workflows disabled for inactivity
        status, payload = _req("GET", f"/repos/{repo}/actions/workflows?per_page=100", token)
        if status == 404 or status == 403:
            print(f"skip: {repo} (HTTP {status}, token cannot access)")
            failed.append(f"{repo}: HTTP {status}")
            continue
        if status >= 400:
            print(f"warn: {repo} list workflows HTTP {status}")
            failed.append(f"{repo}: list workflows HTTP {status}")
            continue
        for wf in (payload or {}).get("workflows") or []:
            if wf.get("state") == "disabled_inactivity":
                wid = wf.get("id")
                st, _ = _req("PUT", f"/repos/{repo}/actions/workflows/{wid}/enable", token)
                print(f"enable {repo} {wf.get('path')} -> HTTP {st}")
        # touch keepalive file
        st, meta = _req("GET", f"/repos/{repo}/contents/.keepalive/timestamp?ref=main", token)
        sha = (meta or {}).get("sha") if st == 200 and isinstance(meta, dict) else None
        body = {
            "message": "chore: keepalive [skip ci]",
            "content": content_b64,
            "branch": "main",
        }
        if sha:
            body["sha"] = sha
        st2, err = _req("PUT", f"/repos/{repo}/contents/.keepalive/timestamp", token, body)
        if st2 in (200, 201):
            print(f"ok: {repo} keepalive {stamp}")
            ok += 1
        else:
            print(f"warn: {repo} write keepalive HTTP {st2}")
            failed.append(f"{repo}: write HTTP {st2}")
    print(f"keepalive_org ok={ok} problems={len(failed)}")
    # Missing PAT coverage is informational; self-keepalive already ran.
    return 0


if __name__ == "__main__":
    sys.exit(main())
