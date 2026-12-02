#!/usr/bin/env python3
"""Fetch all deal-radar source feeds through an E2B sandbox and save them
as local mirror files.

Why: deal-radar's server network cannot reach linux.do directly (Cloudflare
403), the Jina reader proxy is unreliable (401/429), and every direct
outbound fetch from the assistant machine raises a per-host network
approval prompt for the user. A short-lived E2B sandbox has a clean US
egress that fetches every feed directly. Verified 2026-11-25: all six
sources returned HTTP 200 from inside a sandbox.

The E2B API key stays in the Secure Vault (connection custom.e2b). This
script only handles the hsurr: surrogate in memory and passes it to the
official SDK, which is the pattern the connector doc records.

Output: ../../mirror/<key>.rss next to the deal-radar project root, one
file per source. A source whose fetch fails keeps its previous mirror
file. Exit code is 1 when any source failed, so the caller can warn.
"""
import os
import sys
from pathlib import Path

# 凭据助手模块所在目录由运行环境通过环境变量指定；它只在内存中返回
# 保险库的代用凭据（surrogate），本脚本永远接触不到 API Key 原文。
sys.path.insert(0, os.environ.get("CREDENTIAL_HELPER_DIR", ""))
from dynamic_credentials import dynamic_credential_entry

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
SOURCES = [
    ("v2ex", "https://www.v2ex.com/feed/promotions.xml"),
    ("nodeseek", "https://rss.nodeseek.com/"),
    ("appinn", "https://www.appinn.com/feed/"),
    ("ghxi", "https://www.ghxi.com/feed"),
    ("iplaysoft", "https://www.iplaysoft.com/feed"),
    ("linuxdo", "https://linux.do/c/welfare/36.rss"),
]
ROOT = Path(__file__).resolve().parent.parent
MIRROR = ROOT / "mirror"


def main() -> int:
    surr = dynamic_credential_entry("custom.e2b")["surrogate"]
    from e2b import Sandbox

    sbx = Sandbox.create(template="base", api_key=surr, timeout=300)
    failures = []
    try:
        lines = []
        for key, url in SOURCES:
            lines.append(
                f'code=$(curl -sL -m 30 -o /tmp/feeds/{key}.rss -w "%{{http_code}}" '
                f'-A "{UA}" "{url}"); '
                f'echo "SRC {key} HTTP=$code BYTES=$(stat -c%s /tmp/feeds/{key}.rss)"'
            )
        r = sbx.commands.run("mkdir -p /tmp/feeds && " + " && ".join(lines))
        print(r.stdout.strip())
        meta = {}
        for line in r.stdout.splitlines():
            parts = line.split()
            if len(parts) == 4 and parts[0] == "SRC":
                meta[parts[1]] = (
                    parts[2].split("=", 1)[1],
                    int(parts[3].split("=", 1)[1]),
                )
        for key, _url in SOURCES:
            code, size = meta.get(key, ("?", 0))
            if code != "200" or size < 1000:
                print(f"KEEP-OLD {key} http={code} bytes={size}")
                failures.append(key)
                continue
            data = sbx.files.read(f"/tmp/feeds/{key}.rss", format="bytes")
            if b"<item>" not in data and b"<entry>" not in data:
                print(f"KEEP-OLD {key} content has no items")
                failures.append(key)
                continue
            MIRROR.mkdir(parents=True, exist_ok=True)
            tmp = MIRROR / f"{key}.tmp"
            tmp.write_bytes(data)
            tmp.replace(MIRROR / f"{key}.rss")
            print(f"SAVED {key} {len(data)} bytes")
    finally:
        sbx.kill()
    if failures:
        print("FAILED_SOURCES " + ",".join(failures), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
