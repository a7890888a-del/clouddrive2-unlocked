#!/usr/bin/env python3
"""Pull an OCI/Docker image from any registry mirror and unpack every layer.

    set REG=docker.1ms.run          (or registry-1.docker.io when reachable)
    set REPO=imjix/clouddrive2-unlocked
    set TAG=latest
    python3 tools/fetch_image_layers.py

Outputs (next to the script's CWD):
    manifest.json        the manifest actually served
    config.json          image config: env, entrypoint, history, author...
    layers/L{i}_*.tar.gz raw layer blobs (kept, so layers can be inspected alone)
    rootfs/              all layers applied in order

Why per-layer blobs: to prove what changed, you need the *original* file from an
earlier layer (e.g. the official binary that a later COPY overwrote) — unpacking
the final rootfs alone hides it.

Notes:
  * Docker Hub (registry-1.docker.io / hub.docker.com) is often unreachable from
    some networks; the mirrors below work with the same v2 API + a token endpoint.
  * Blob downloads redirect to a CDN that rejects a forwarded Authorization
    header, hence the custom redirect handler.
"""
import io
import json
import os
import struct
import sys
import tarfile
import time
import urllib.parse
import urllib.request

REG = os.environ.get("REG", "docker.1ms.run")
REPO = os.environ.get("REPO", "imjix/clouddrive2-unlocked")
TAG = os.environ.get("TAG", "latest")
OUT = os.environ.get("OUT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "analysis"))
UA = "Mozilla/5.0 (compatible; image-layer-inspector/1.0)"

ACCEPT = ", ".join([
    "application/vnd.docker.distribution.manifest.list.v2+json",
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
    "application/vnd.oci.image.manifest.v1+json",
])


class NoAuthRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None:
            new.remove_header("Authorization")
            new.add_unredirected_header("User-Agent", UA)
        return new


OPENER = urllib.request.build_opener(NoAuthRedirect)


def get(url, headers=None, raw=True, tries=4):
    h = {"User-Agent": UA}
    h.update(headers or {})
    last = None
    for attempt in range(tries):
        try:
            with OPENER.open(urllib.request.Request(url, headers=h), timeout=300) as r:
                d = r.read()
                return d if raw else (d, dict(r.headers))
        except Exception as e:  # transient TLS/CDN errors are common on mirrors
            last = e
            time.sleep(2 + attempt * 2)
    raise last


def token(reg, repo):
    for path in (f"https://{reg}/openapi/v1/auth/token?service={reg}&scope=repository:{repo}:pull",
                 f"https://auth.docker.io/token?service=registry.docker.io&scope=repository:{repo}:pull"):
        try:
            j = json.loads(get(path, raw=True))
            return j.get("token") or j.get("access_token")
        except Exception:
            continue
    raise SystemExit(f"cannot get a pull token from {reg}")


def main():
    os.makedirs(OUT, exist_ok=True)
    tk = token(REG, REPO)
    H = {"Authorization": "Bearer " + tk, "Accept": ACCEPT}
    base = f"https://{REG}/v2/{REPO}"

    m = json.loads(get(f"{base}/manifests/{TAG}", H, raw=True))
    json.dump(m, open(os.path.join(OUT, "manifest.json"), "w"), indent=2)
    print("[manifest]", m.get("mediaType"))

    if "manifests" in m:  # multi-arch index
        for d in m["manifests"]:
            print("   ", d.get("platform"), d["digest"])
        pick = next((d for d in m["manifests"] if (d.get("platform") or {}).get("architecture") == "amd64"), None)
        if not pick:
            raise SystemExit("no amd64 manifest in index")
        m = json.loads(get(f"{base}/manifests/{pick['digest']}", H, raw=True))
        json.dump(m, open(os.path.join(OUT, "manifest.amd64.json"), "w"), indent=2)

    cfg = json.loads(get(f"{base}/blobs/{m['config']['digest']}", H, raw=True))
    json.dump(cfg, open(os.path.join(OUT, "config.json"), "w"), indent=2)
    print("[config] created:", cfg.get("created"), "author:", cfg.get("author"))
    print("[env]", cfg["config"].get("Env"))
    for h in cfg.get("history", []):
        if not h.get("empty_layer"):
            print("[history]", h.get("created_by", "")[:160])

    ldir = os.path.join(OUT, "layers")
    rootfs = os.path.join(OUT, "rootfs")
    os.makedirs(ldir, exist_ok=True)
    os.makedirs(rootfs, exist_ok=True)

    for i, layer in enumerate(m["layers"]):
        dg, size, media = layer["digest"], layer["size"], layer["mediaType"]
        blob = os.path.join(ldir, f"L{i}_{dg.split(':')[1][:12]}.tar.gz")
        print(f"[L{i}] {size/1e6:.2f}MB {media}", flush=True)
        if not os.path.exists(blob) or os.path.getsize(blob) != size:
            open(blob, "wb").write(get(f"{base}/blobs/{dg}", H, raw=True))
        # unpack this layer alone (for evidence) and into the merged rootfs
        for dest in (os.path.join(ldir, f"L{i}"), rootfs):
            try:
                with tarfile.open(blob, "r:*") as tf:
                    tf.extractall(dest, filter="fully_trusted")
            except Exception as e:
                print("   unpack note:", e)
    print("DONE:", OUT)


if __name__ == "__main__":
    main()
