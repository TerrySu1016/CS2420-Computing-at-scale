"""Assemble the local LC paper handoff, including data missed by old ZIPs.

This creates new files only. It neither runs experiments nor contacts a cloud.
Large data goes in independent ZIP assets; source and small records go in Git.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import time
import zipfile

REPO = "TerrySu1016/CS2420-Computing-at-scale"
TAG = "full-paper-2026-12-09"
HISTORICAL = "Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.zip"
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "obj_dir", ".locks", "transport"}
SKIP_SUFFIXES = {".pyc", ".o", ".a", ".gch", ".exe", ".vvp", ".gstmp", ".aux", ".blg", ".out", ".fls", ".fdb_latexmk"}
SECRET = re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:ghp_|gho_|github_pat_|hf_)[A-Za-z0-9_]{25,}")
TEXT_SUFFIXES = {".py", ".md", ".json", ".jsonl", ".csv", ".txt", ".log", ".sh", ".ps1", ".toml", ".yml", ".yaml", ".tex", ".bib", ".tcl"}
CHUNK = 4 * 1024 * 1024


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def safe_name(name):
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or "\\" in name or ":" in name:
        raise ValueError(f"Unsafe relative path: {name}")
    return p


def dump(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--mway-results", type=Path, required=True)
    args = parser.parse_args()
    root, dest, assets = args.source.resolve(), args.destination.resolve(), args.assets.resolve()
    if dest.is_relative_to(root) or dest == root:
        raise ValueError("Use a new destination outside the source checkout")
    if dest.exists() and any(p.name != "handoff.py" for p in dest.iterdir()):
        raise ValueError("Destination already contains a handoff; refusing to overwrite")
    dest.mkdir(parents=True, exist_ok=True)
    assets.mkdir(parents=True, exist_ok=False)
    old_path = root / "output/releases" / HISTORICAL
    with zipfile.ZipFile(old_path) as old:
        old_manifest = json.loads(old.read("FINAL_REPORT_MANIFEST.json"))
        expected = {r["path"]: r for r in old_manifest["files"]}
        chosen = {}
        historical_manifests = {"FINAL_REPORT_MANIFEST.json", "LC_RELEASE_MANIFEST.json", "BRANCH_RELEASE_MANIFEST.json"}
        for info in old.infolist():
            if info.is_dir():
                continue
            safe_name(info.filename)
            name = info.filename
            if name in historical_manifests:
                name = "historical_manifests/" + name
            elif name == "README.md":
                continue  # The handoff gets its own entry point.
            chosen[name] = ("archive", info.filename, info.file_size)
        junctions = {}

        def add_tree(source, prefix):
            if not source.is_dir():
                raise FileNotFoundError(source)
            visited = set()
            for base, dirs, files in os.walk(source, followlinks=True):
                resolved = Path(base).resolve()
                if resolved in visited:
                    dirs[:] = []
                    continue
                visited.add(resolved)
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("obj_"))
                for d in dirs:
                    p = Path(base) / d
                    if p.is_symlink() or p.is_junction():
                        junctions[(Path(prefix) / p.relative_to(source)).as_posix()] = str(p.resolve())
                for n in sorted(files):
                    p = Path(base) / n
                    if p.suffix.lower() in SKIP_SUFFIXES:
                        continue
                    name = (Path(prefix) / p.relative_to(source)).as_posix()
                    if any(x in name.lower() for x in ("ed25519", "id_rsa", "credentials", "/.env")):
                        raise ValueError(f"Unexpected sensitive path: {name}")
                    chosen[name] = ("local", p, p.stat().st_size)

        for directory in ("ccpack", "hardware", "tests", "cluster", "paper", "reports", "final_presentation_20261201"):
            add_tree(root / directory, directory)
        for p in sorted((root / "validation").iterdir()):
            if p.is_file():
                chosen[p.relative_to(root).as_posix()] = ("local", p, p.stat().st_size)
            elif p.name not in {"results", "logs", "__pycache__"}:
                add_tree(p, p.relative_to(root).as_posix())
        for name in ("lc_20261201", "lc_branch_20261201"):
            add_tree(root / "validation/results" / name, "validation/results/" + name)
        add_tree(args.mway_results.resolve(), "validation/results/lc_mway_20261204")
        add_tree(root / "output/pdf", "output/pdf")
        for p in root.iterdir():
            if p.is_file() and p.name != "README.md" and p.suffix in {".md", ".py", ".bib", ".txt", ".jsonl"}:
                chosen[p.name] = ("local", p, p.stat().st_size)

        total = sum(x[2] for x in chosen.values())
        if shutil.disk_usage(dest).free < total * 2 + 5 * 1024**3:
            raise OSError("Insufficient room for the handoff and compressed release assets")
        print(json.dumps({"phase": "copy", "files": len(chosen), "bytes": total}), flush=True)
        manifest, recovered, copied_bytes = [], [], 0
        last = time.monotonic()
        for i, (name, (kind, source, size)) in enumerate(sorted(chosen.items()), 1):
            safe_name(name)
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            h = hashlib.sha256()
            before = source.stat() if kind == "local" else None
            source_stream = source.open("rb") if kind == "local" else old.open(source)
            tail = b""
            with source_stream as reader, target.open("xb") as writer:
                for block in iter(lambda: reader.read(CHUNK), b""):
                    if target.suffix.lower() in TEXT_SUFFIXES:
                        if SECRET.search(tail + block):
                            raise ValueError(f"Possible credential in {name}; no content printed")
                        tail = block[-256:]
                    h.update(block)
                    writer.write(block)
            if target.stat().st_size != size:
                raise ValueError(f"Source size changed: {name}")
            if before:
                after = source.stat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                    raise ValueError(f"Source changed during copy: {name}")
            elif source in expected:
                if h.hexdigest() != expected[source]["sha256"]:
                    raise ValueError(f"Historical archive hash mismatch: {source}")
            if kind == "archive" and not (root / source).is_file() and not name.startswith("historical_manifests/"):
                recovered.append(name)
            group = "evidence"
            if "/endpoints/" in name or "/endpoint_data/" in name:
                group = "fitted-payloads"
            elif name.startswith("validation/results/lc_20261201/cache/"):
                group = "moment-cache"
            storage = "release" if group != "evidence" or size > 4 * 1024**2 or target.suffix in {".pt", ".odb", ".guide"} else "git"
            manifest.append({"path": name, "bytes": size, "sha256": h.hexdigest(), "storage": storage, "group": group, "source": kind})
            copied_bytes += size
            if time.monotonic() - last > 20:
                print(json.dumps({"phase": "copy", "done": i, "bytes": copied_bytes}), flush=True)
                last = time.monotonic()

    by_name = {}
    for r in manifest:
        if r["path"].endswith(".pt"):
            by_name.setdefault(Path(r["path"]).name, []).append(r)
    availability = []
    for study in ("lc_20261201", "lc_branch_20261201"):
        index = json.loads((dest / "validation/results" / study / "payload_index.json").read_text())
        for r in index["records"]:
            endpoint = r.get("endpoint") or r["gcs_uri"].rsplit("/", 1)[1]
            sha = r.get("sha256") or r["expected_sha256"]
            matches = [x for x in by_name.get(endpoint, []) if x["sha256"] == sha]
            availability.append({"study": study, "endpoint": endpoint, "expected_sha256": sha,
                "included_paths": [x["path"] for x in matches],
                "availability": "included_and_hash_verified" if matches else "absent_from_local_handoff",
                "remote_records": r.get("copies") or [{"uri": r["gcs_uri"], "generation": r["generation"], "bytes": r["bytes"]}]})
    dump(dest / "LOCAL_PAYLOAD_AVAILABILITY.json", {"records": availability,
        "included": sum(bool(r["included_paths"]) for r in availability),
        "absent": sum(not r["included_paths"] for r in availability),
        "scope": "Current local availability only. Cloud objects were not downloaded or revalidated in this handoff."})
    dump(dest / "PROVENANCE.json", {"source_checkout": str(root), "source_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
        "historical_archive": HISTORICAL, "historical_archive_sha256": digest(old_path),
        "recovered_from_archive": recovered, "materialized_directory_links": junctions,
        "external_results_imported": str(args.mway_results.resolve()),
        "scope": "LC reference and branch paper evidence, latest source, final report, local LC moments/payloads, and separate December 4 follow-up. Not a backup of unrelated historical fitted-model caches.",
        "exclusions": ["Credentials and cloud deployment keys", "Virtual environments and compiled executables", "Pretrained weights (pinned download instructions included)", "Redundant transport ZIPs", "Unrelated historical fitted-model caches", "Cloud-only endpoint payloads"]})

    archives = []
    for group in ("evidence", "fitted-payloads", "moment-cache"):
        batches, batch, batch_bytes = [], [], 0
        for row in manifest:
            if row["storage"] != "release" or row["group"] != group:
                continue
            if row["bytes"] > 1500 * 1024**2:
                raise ValueError(f"Single file exceeds asset batch budget: {row['path']}")
            if batch and batch_bytes + row["bytes"] > 1500 * 1024**2:
                batches.append(batch); batch, batch_bytes = [], 0
            batch.append(row); batch_bytes += row["bytes"]
        if batch:
            batches.append(batch)
        for number, batch in enumerate(batches, 1):
            filename = f"{group}-{number:02d}.zip"
            path = assets / filename
            print(json.dumps({"phase": "archive", "asset": filename, "files": len(batch), "bytes": sum(r["bytes"] for r in batch)}), flush=True)
            with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as z:
                for row in batch:
                    z.write(dest / row["path"], row["path"])
                    row["asset"] = filename
            if path.stat().st_size >= 2 * 1024**3:
                raise ValueError(f"GitHub release asset too large: {filename}")
            with zipfile.ZipFile(path) as z:
                failed = z.testzip()
                if failed:
                    raise ValueError(f"ZIP CRC failed: {failed}")
            archives.append({"name": filename, "group": group, "bytes": path.stat().st_size,
                "sha256": digest(path), "files": len(batch)})

    dump(dest / "HANDOFF_MANIFEST.json", {"format": 1, "repository": REPO, "release_tag": TAG,
        "files": manifest, "assets": archives, "manifest_scope": "Scientific payload files; handoff tools, README and verification receipts are versioned separately in Git."})
    release_paths = [r["path"] for r in manifest if r["storage"] == "release"]
    (dest / ".gitignore").write_text("# Scientific binaries are distributed in the linked GitHub release.\n" + "\n".join("/" + p for p in release_paths) + "\n__pycache__/\n.pytest_cache/\n/.downloads/\n", encoding="utf-8", newline="\n")
    summary = {"status": "assembled", "files": len(manifest), "bytes": sum(r["bytes"] for r in manifest),
        "git_files": sum(r["storage"] == "git" for r in manifest), "git_bytes": sum(r["bytes"] for r in manifest if r["storage"] == "git"),
        "release_assets": len(archives), "release_bytes": sum(r["bytes"] for r in archives),
        "recovered_historical_files": len(recovered), "local_payloads": sum(bool(r["included_paths"]) for r in availability),
        "unavailable_payloads": sum(not r["included_paths"] for r in availability)}
    dump(assets / "assembly_receipt.json", summary)
    templates = Path(__file__).resolve().parents[1] / "full_paper"
    for name in ("README.md", "handoff.py"):
        if not (dest / name).exists():
            shutil.copyfile(templates / name, dest / name)
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
