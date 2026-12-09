"""Merge the two verified scientific releases and add the course deliverables.

Streams archives rather than unpacking their ~1.8 GB contents on the D: drive.
Historical payloads are preserved byte-for-byte; differing overlaps are errors.
"""
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu"
DEST = ROOT / "output/releases" / f"{STEM}.zip"
SOURCES = [ROOT / "output/releases" / name for name in
           ("OneShot_LC_Transformer_2026-12-01.zip", "LC_Branch_Replication_2026-12-01.zip")]
assert json.loads((HERE / "format_audit.json").read_text())["status"] == "passed"
assert json.loads((HERE / "pdf_review.json").read_text())["status"] == "passed"
review = json.loads((HERE / "pdf_review.json").read_text())
assert review["pdf_sha256"] == hashlib.sha256((ROOT / "output/pdf" / f"{STEM}.pdf").read_bytes()).hexdigest()
archives = [zipfile.ZipFile(p) for p in SOURCES]
entries = {}
overlaps = 0
for archive in archives:
    for info in archive.infolist():
        if info.is_dir():
            continue
        name = info.filename
        assert not name.startswith(("/", "\\")) and ".." not in Path(name).parts
        if name in entries:
            old, oldinfo = entries[name]
            assert (oldinfo.CRC, oldinfo.file_size) == (info.CRC, info.file_size), name
            assert hashlib.sha256(old.read(name)).digest() == hashlib.sha256(archive.read(name)).digest(), name
            overlaps += 1
        else:
            entries[name] = (archive, info)
additions = {}
for p in HERE.rglob("*"):
    if p.is_file() and p.suffix in (".py", ".tex", ".bib", ".md", ".json", ".pdf", ".png") and "__pycache__" not in p.parts:
        if p.name == "main.pdf":
            continue
        additions[p.relative_to(ROOT).as_posix()] = p
for name in ("README_FINAL_REPORT.md", f"output/pdf/{STEM}.pdf"):
    additions[name] = ROOT / name
additions["README.md"] = ROOT / "README_FINAL_REPORT.md"
assert not (entries.keys() & additions.keys()), "Unexpected payload replacement"
secret = re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|hf_[A-Za-z0-9]{25,}")
for p in additions.values():
    if p.suffix not in (".pdf", ".png"):
        assert not secret.search(p.read_bytes()), p
manifest = []
fd, temporary = tempfile.mkstemp(prefix="team5_final_", suffix=".zip")
import os
os.close(fd)
try:
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as out:
        for name in sorted(set(entries) | set(additions)):
            digest = hashlib.sha256(); size = 0
            source = (entries[name][0].open(name) if name in entries else additions[name].open("rb"))
            with source, out.open(name, "w", force_zip64=True) as target:
                for block in iter(lambda: source.read(1024*1024), b""):
                    digest.update(block); size += len(block); target.write(block)
            manifest.append({"path": name, "bytes": size, "sha256": digest.hexdigest()})
        out.writestr("FINAL_REPORT_MANIFEST.json", json.dumps({
            "format": 1, "description": "Team 5 final report, code, and frozen evidence",
            "identical_overlap_entries": overlaps,
            "historical_archives": [{"name": p.name, "sha256": hashlib.file_digest(p.open("rb"), "sha256").hexdigest()} for p in SOURCES],
            "files": manifest}, indent=2)+"\n")
    shutil.copyfile(temporary, DEST)
finally:
    Path(temporary).unlink(missing_ok=True)
    for archive in archives:
        archive.close()
with DEST.open("rb") as handle:
    digest = hashlib.file_digest(handle, "sha256").hexdigest()
receipt = {"status": "packaged", "zip": DEST.relative_to(ROOT).as_posix(),
           "files": len(manifest)+1, "bytes": DEST.stat().st_size,
           "sha256": digest, "identical_overlap_entries": overlaps}
DEST.with_suffix(".json").write_text(json.dumps(receipt, indent=2)+"\n")
print(json.dumps(receipt, indent=2))
