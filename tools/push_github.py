#!/usr/bin/env python3
"""Push this directory to GitHub using only the REST API (no git binary needed).

    set GITHUB_TOKEN=ghp_xxx      # needs the `repo` scope
    set GITHUB_USER=your-login    # optional, auto-detected from the token
    set REPO_NAME=clouddrive2-unlocked
    set PRIVATE=0
    python tools/push_github.py

Creates the repository when missing and uploads every file with the Contents API
(which also bootstraps a brand-new empty repository — the Git Data API refuses to
create blobs until the first commit exists). Existing files are updated in place.
Files above 90 MB are skipped: keep build products out of the repo.
"""
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "build", "node_modules", "__pycache__", ".venv", "dist", "analysis"}
MAX_BLOB = 90 * 1024 * 1024
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")


def api(method, path, payload=None):
    url = path if path.startswith("http") else API + path
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("Authorization", "Bearer " + TOKEN)
    req.add_header("User-Agent", "cd2-unlocked-publisher")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            body = r.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        print(f"[!] {method} {url} -> {e.code}\n{body[:600]}")
        raise


def walk():
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in sorted(files):
            p = os.path.join(base, f)
            rel = os.path.relpath(p, ROOT).replace("\\", "/")
            size = os.path.getsize(p)
            if size > MAX_BLOB:
                print(f"  skip (>{MAX_BLOB // 1024 // 1024} MB): {rel} {size / 1e6:.1f} MB")
                continue
            yield rel, p


def ensure_repo():
    if os.environ.get("GITHUB_REPO"):
        return os.environ["GITHUB_REPO"].split("/", 1)
    me = api("GET", "/user")
    owner = os.environ.get("GITHUB_USER") or me["login"]
    name = os.environ.get("REPO_NAME", "clouddrive2-unlocked")
    try:
        api("POST", "/user/repos", {
            "name": name,
            "description": "CloudDrive2 v1.2.0 unlocked image: docker usage, reproducible build and binary patch notes",
            "private": os.environ.get("PRIVATE", "0") == "1",
            "has_issues": True,
            "has_wiki": False,
            "has_projects": False,
        })
        print("created repo:", f"{owner}/{name}")
    except urllib.error.HTTPError as e:
        if e.code != 422:  # 422 = already exists on this account
            raise
        print("repo already exists, reusing:", f"{owner}/{name}")
    return owner, name


def main():
    if not TOKEN:
        print("GITHUB_TOKEN is required (repo scope).")
        return 2
    owner, name = ensure_repo()
    branch = os.environ.get("BRANCH", "main")
    msg = os.environ.get("COMMIT_MSG", "docs: CloudDrive2 v1.2.0 unlocked — usage, build and patch notes")

    ok, fail = 0, 0
    for rel, path in walk():
        raw = open(path, "rb").read()
        payload = {"message": msg, "content": base64.b64encode(raw).decode(), "branch": branch}
        try:
            cur = api("GET", f"/repos/{owner}/{name}/contents/{urllib.parse.quote(rel)}?ref={branch}")
            if isinstance(cur, dict) and cur.get("sha"):
                payload["sha"] = cur["sha"]
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
        try:
            api("PUT", f"/repos/{owner}/{name}/contents/{urllib.parse.quote(rel)}", payload)
            ok += 1
            print(f"  + {rel} ({len(raw)} B)")
        except urllib.error.HTTPError:
            fail += 1
    print(f"\nPUSHED {ok} file(s), {fail} failed -> https://github.com/{owner}/{name}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
