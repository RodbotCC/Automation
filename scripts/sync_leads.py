#!/usr/bin/env python3
"""Sync leads from a Close.com saved search into per-lead folders under leads/.

Reads CLOSE_API_KEY from .env at the repo root. For each lead returned by the
saved search, creates leads/<sanitized-name>/ and writes lead.json with the
full Close payload. Idempotent: re-running refreshes lead.json without
disturbing sibling files routines may have written.
"""

from __future__ import annotations

import json
import os
import re
import sys
from base64 import b64encode
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = REPO_ROOT / ".env"
LEADS_DIR = REPO_ROOT / "leads"
SAVED_SEARCH_ID = "save_9NOOd8EC1ljG0n6Pq1J1aryvsjYrGoFfSpu2mLBPvok"
EXPECTED_COUNT = 28
PAGE_SIZE = 100
API_ROOT = "https://api.close.com/api/v1"

INVALID_FS_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
WHITESPACE = re.compile(r"\s+")
MAX_NAME_LEN = 80


def load_env(path: Path) -> dict[str, str]:
    if not path.exists():
        sys.exit(f"error: {path} not found. Copy .env.example and fill it in.")
    out: dict[str, str] = {}
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        out[key.strip()] = value.strip().strip('"').strip("'")
    return out


def basic_auth_header(api_key: str) -> str:
    token = b64encode(f"{api_key}:".encode()).decode()
    return f"Basic {token}"


def http_get(url: str, auth_header: str) -> dict:
    req = Request(url, headers={"Authorization": auth_header, "Accept": "application/json"})
    try:
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except HTTPError as e:
        body = e.read().decode(errors="replace")
        sys.exit(f"error: HTTP {e.code} from Close: {body[:500]}")
    except URLError as e:
        sys.exit(f"error: network failure talking to Close: {e}")


def fetch_all_leads(api_key: str) -> list[dict]:
    auth = basic_auth_header(api_key)
    leads: list[dict] = []
    skip = 0
    while True:
        params = urlencode({"saved_search_id": SAVED_SEARCH_ID, "_limit": PAGE_SIZE, "_skip": skip})
        payload = http_get(f"{API_ROOT}/lead/?{params}", auth)
        batch = payload.get("data", [])
        leads.extend(batch)
        if not payload.get("has_more"):
            break
        skip += len(batch) or PAGE_SIZE
    return leads


def sanitize(name: str) -> str:
    cleaned = INVALID_FS_CHARS.sub(" ", name).strip().strip(".")
    cleaned = WHITESPACE.sub(" ", cleaned)
    if len(cleaned) > MAX_NAME_LEN:
        cleaned = cleaned[:MAX_NAME_LEN].rstrip()
    return cleaned or "unnamed"


def folder_name_for(lead: dict, used: set[str]) -> str:
    raw = lead.get("display_name") or lead.get("name") or lead["id"]
    base = sanitize(raw)
    if base not in used:
        used.add(base)
        return base
    suffix = lead["id"][-6:]
    candidate = f"{base} - {suffix}"
    used.add(candidate)
    return candidate


def write_lead(lead: dict, folder: Path) -> bool:
    created = not folder.exists()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "lead.json").write_text(json.dumps(lead, indent=2, sort_keys=True) + "\n")
    return created


def main() -> int:
    env = load_env(ENV_FILE)
    api_key = env.get("CLOSE_API_KEY")
    if not api_key:
        sys.exit("error: CLOSE_API_KEY missing from .env")

    print(f"fetching leads for saved_search_id={SAVED_SEARCH_ID}")
    leads = fetch_all_leads(api_key)
    print(f"got {len(leads)} leads from Close")
    if len(leads) != EXPECTED_COUNT:
        print(f"warning: expected {EXPECTED_COUNT}, got {len(leads)} (saved-search drift is normal)")

    LEADS_DIR.mkdir(exist_ok=True)
    used: set[str] = set()
    created = updated = 0
    for lead in leads:
        name = folder_name_for(lead, used)
        folder = LEADS_DIR / name
        if write_lead(lead, folder):
            created += 1
        else:
            updated += 1

    print(f"done: created {created}, updated {updated}, total seen {len(leads)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
