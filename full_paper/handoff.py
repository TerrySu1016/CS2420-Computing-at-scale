"""Restore and verify this paper's frozen data using Python's standard library."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import tempfile
from urllib.parse import quote
from urllib.request import urlopen
import zipfile

ROOT = Path(__file__).resolve().parent


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def target(name):
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or "\\" in name or ":" in name:
        raise ValueError(f"Unsafe path: {name}")
    out = ROOT / name
    if not out.resolve().is_relative_to(ROOT):
        raise ValueError(f"Path leaves handoff: {name}")
    return out


def matches(path, entry):
    return path.is_file() and path.stat().st_size == entry["bytes"] and sha(path) == entry["sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["verify", "restore"])
    parser.add_argument("--code-only", action="store_true", help="Verify Git-tracked payloads without downloading evidence")
    parser.add_argument("--all-local-data", action="store_true", help="Include optional locally retained fits and moment caches")
    parser.add_argument("--assets-dir", type=Path, help="Use already downloaded release ZIPs, without network access")
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    if args.code_only and (args.command == "restore" or args.all_local_data):
        parser.error("--code-only is only valid for verify, without --all-local-data")
    manifest = json.loads((ROOT / "HANDOFF_MANIFEST.json").read_text(encoding="utf-8"))
    rows = [r for r in manifest["files"] if (r["storage"] == "git" if args.code_only else args.all_local_data or r["group"] == "evidence")]
    if len({r["path"] for r in rows}) != len(rows):
        raise ValueError("Duplicate manifest paths")
    for row in rows:
        target(row["path"])
    if args.command == "restore":
        downloads = args.assets_dir.resolve() if args.assets_dir else ROOT / ".downloads"
        downloads.mkdir(parents=True, exist_ok=True)
        for asset in manifest["assets"]:
            required = [r for r in rows if r.get("asset") == asset["name"]]
            if not required or all(matches(target(r["path"]), r) for r in required):
                continue
            archive = downloads / asset["name"]
            if not archive.exists():
                if args.assets_dir:
                    raise FileNotFoundError(archive)
                # The project is public: reviewers need no account, token, or CLI.
                url = (f"https://github.com/{manifest['repository']}/releases/download/"
                       f"{quote(manifest['release_tag'], safe='')}/{quote(asset['name'], safe='')}")
                fd, name = tempfile.mkstemp(prefix=asset["name"] + ".", suffix=".partial", dir=downloads)
                partial = Path(name)
                try:
                    print(f"Downloading {asset['name']} from the public GitHub release", flush=True)
                    with os.fdopen(fd, "wb") as writer, urlopen(url, timeout=60) as source:
                        shutil.copyfileobj(source, writer, 4 * 1024**2)
                    if not matches(partial, asset):
                        raise ValueError(f"Release asset checksum failed: {asset['name']}")
                    os.replace(partial, archive)
                finally:
                    partial.unlink(missing_ok=True)
            if not matches(archive, asset):
                raise ValueError(f"Release asset checksum failed: {asset['name']}")
            expected = {r["path"]: r for r in required}
            with zipfile.ZipFile(archive) as z:
                names = z.namelist()
                if len(names) != len(set(names)) or set(names) != set(expected):
                    raise ValueError(f"Unexpected archive members: {asset['name']}")
                for name in names:
                    path = target(name)
                    row = expected[name]
                    if matches(path, row):
                        continue
                    # Preserve local modifications instead of overwriting them.
                    if path.exists():
                        raise FileExistsError(f"Local file differs from release; move it aside first: {name}")
                    if z.getinfo(name).file_size != row["bytes"]:
                        raise ValueError(f"Archive size differs: {name}")
                    path.parent.mkdir(parents=True, exist_ok=True)
                    fd, temporary_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".handoff-partial", dir=path.parent)
                    temporary = Path(temporary_name)
                    try:
                        with os.fdopen(fd, "wb") as writer, z.open(name) as source:
                            shutil.copyfileobj(source, writer, 4 * 1024**2)
                        if not matches(temporary, row):
                            raise ValueError(f"Extracted file checksum failed: {name}")
                        os.replace(temporary, path)
                    finally:
                        temporary.unlink(missing_ok=True)
            print(f"Restored {asset['name']}", flush=True)
    missing, mismatched = [], []
    for row in rows:
        path = target(row["path"])
        if not path.is_file():
            missing.append(row["path"])
        elif not matches(path, row):
            mismatched.append(row["path"])
    result = {"status": "passed" if not missing and not mismatched else "failed",
        "scope": "git" if args.code_only else "all_local_data" if args.all_local_data else "paper_evidence",
        "files_checked": len(rows), "bytes_expected": sum(r["bytes"] for r in rows),
        "missing": missing, "mismatched": mismatched}
    if args.receipt:
        args.receipt.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=2))
    if missing or mismatched:
        print("Restore the release data before verifying; see README.md.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
