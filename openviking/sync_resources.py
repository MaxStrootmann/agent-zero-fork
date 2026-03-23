#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path
from urllib import error, request


ROOT = Path(__file__).resolve().parents[1]
OPENVIKING_URL = os.getenv("A0_OPENVIKING_URL", "http://127.0.0.1:1933").rstrip("/")
OPENVIKING_KEY = os.getenv("A0_OPENVIKING_API_KEY", "").strip()
TIMEOUT = float(os.getenv("A0_OPENVIKING_TIMEOUT", "60"))

SYNC_TARGETS = [
    (ROOT / "skills", "viking://resources/slimkees/skills/"),
    (ROOT / "projects", "viking://resources/slimkees/projects/"),
    (ROOT / "knowledge", "viking://resources/slimkees/knowledge/"),
]


def post_json(path: str, payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = request.Request(
        f"{OPENVIKING_URL}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    if OPENVIKING_KEY:
        req.add_header("X-API-Key", OPENVIKING_KEY)
    with request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def sync_target(source: Path, target_uri: str) -> None:
    if not source.exists():
        print(f"skip missing path: {source}")
        return

    payload = {
        "path": str(source),
        "target": target_uri,
        "reason": "Slimkees Agent Zero context",
        "wait": True,
    }
    print(f"syncing {source} -> {target_uri}")
    response = post_json("/api/v1/resources", payload)
    print(json.dumps(response, indent=2))


def main() -> int:
    try:
        for source, target_uri in SYNC_TARGETS:
            sync_target(source, target_uri)
        return 0
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(body, file=sys.stderr)
        return 1
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
