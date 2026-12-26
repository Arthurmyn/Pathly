"""Archive the official pages behind lib/data/official-records.json and check the quotes (DIP-54).

Usage:  python3 scripts/snapshot_sources.py            fetch the pages not archived yet, write snapshots and manifest
        python3 scripts/snapshot_sources.py --refresh  fetch every page again (replaces the archived copies)
        python3 scripts/snapshot_sources.py --verify   check the records against the stored snapshots

For every page listed in the records file the raw HTML is stored gzipped as
docs/snapshots/<ID>/<page>.html.gz, and docs/snapshots/manifest.json holds URL, HTTP status, retrieval
date, size and SHA-256 of the stored bytes. --verify fails when a quoted sentence of a record is not in the
text of its snapshot, so a record can never claim something the archived page does not say.
"""
import gzip
import hashlib
import html
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
ROOT = Path(__file__).resolve().parents[3]
RECORDS = ROOT / "src/frontend/lib/data/official-records.json"
SNAP = ROOT / "docs/snapshots"


def visible_text(raw: bytes) -> str:
    s = raw.decode("utf-8", errors="ignore")
    s = re.sub(r"(?is)<(script|style|noscript).*?</\1>", "", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s+", " ", s).strip()


def fetch() -> None:
    data = json.loads(RECORDS.read_text())
    mpath = SNAP / "manifest.json"
    manifest = json.loads(mpath.read_text()) if mpath.exists() else {}
    refresh = "--refresh" in sys.argv
    for pid, prog in data["programmes"].items():
        for name, page in prog["pages"].items():
            old = manifest.get(f"{pid}/{name}")
            if old and old.get("file") and old["url"] == page["url"] and not refresh:
                continue  # an archived page is evidence of its date; it is replaced only with --refresh
            (SNAP / pid).mkdir(parents=True, exist_ok=True)
            tmp = SNAP / pid / f"{name}.tmp"
            out = subprocess.run(["curl", "-sSL", "-m", "40", "-A", UA, "-o", str(tmp), "-w", "%{http_code}", page["url"]], capture_output=True, text=True)
            status = int(out.stdout or 0)
            raw = tmp.read_bytes() if tmp.exists() else b""
            tmp.unlink(missing_ok=True)
            entry = {"id": pid, "page": name, "url": page["url"], "httpStatus": status, "retrievedAt": date.today().isoformat()}
            if status == 200 and len(visible_text(raw)) > 500:
                stored = gzip.compress(raw, mtime=0)
                path = SNAP / pid / f"{name}.html.gz"
                path.write_bytes(stored)
                entry.update(file=str(path.relative_to(ROOT)), bytes=len(raw), sha256=hashlib.sha256(stored).hexdigest())
            else:
                entry["file"] = None
                entry["problem"] = "blocked or empty (needs a browser)" if status in (200, 403) else f"HTTP {status}"
            manifest[f"{pid}/{name}"] = entry
            print(pid, name, status, entry.get("bytes", "-"))
    (SNAP / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")


def verify() -> int:
    data = json.loads(RECORDS.read_text())
    bad = 0
    for pid, prog in data["programmes"].items():
        texts = {}
        for name in prog["pages"]:
            path = SNAP / pid / f"{name}.html.gz"
            texts[name] = visible_text(gzip.decompress(path.read_bytes())) if path.exists() else None
        items = ([("deadline", prog["deadline"])] if prog["deadline"] else []) + list(prog["requirements"].items()) + [(f["key"], f) for f in prog["facts"]]
        for key, rec in items:
            text = texts.get(rec.get("page", "main"))
            if text is None:
                print(f"{pid} {key}: no snapshot"); bad += 1
            elif re.sub(r"\s+", " ", rec["quote"]).strip() not in text:
                print(f"{pid} {key}: quote not in snapshot"); bad += 1
    print("ok" if not bad else f"{bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(verify() if "--verify" in sys.argv else fetch() or 0)
