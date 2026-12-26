#!/usr/bin/env python3
"""Zero-dependency CLI client to push text or Music Cards to astrbot_plugin_second_brain."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request


def main() -> int:
    parser = argparse.ArgumentParser(description="Push text or Music Card to Second Brain AstrBot plugin")
    parser.add_argument("--base-url", required=True, help="e.g. http://127.0.0.1:6190")
    parser.add_argument("--token", required=True, help="push_server.auth_token")
    parser.add_argument("--target", required=True, help="Configured push_targets[].name")
    parser.add_argument("--kind", choices=["text", "music"], default="text")
    parser.add_argument("--text", default="")
    parser.add_argument("--title", default="")
    parser.add_argument("--singer", default="")
    parser.add_argument("--audio-url", default="")
    parser.add_argument("--url", default="")
    parser.add_argument("--cover-url", default="")
    parser.add_argument("--duration-sec", type=float, default=0)
    args = parser.parse_args()

    payload = {
        "target": args.target,
        "kind": args.kind,
        "text": args.text,
    }
    if args.kind == "music":
        payload.update({
            "title": args.title,
            "singer": args.singer,
            "url": args.url or args.audio_url,
            "audio_url": args.audio_url or args.url,
            "cover_url": args.cover_url,
            "duration_sec": args.duration_sec or None,
        })

    req = urllib.request.Request(
        f"{args.base_url.rstrip('/')}/push",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {args.token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        sys.stdout.write(resp.read().decode("utf-8") + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
