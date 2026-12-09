"""Check all submission payload hashes using only Python's standard library."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile


def main():
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--zip", type=Path)
    source.add_argument("--extracted", type=Path)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    archive = zipfile.ZipFile(args.zip) if args.zip else None
    root = args.extracted.resolve() if args.extracted else None
    if archive:
        names = archive.namelist()
        assert len(names) == len(set(names)), "Duplicate ZIP entries"
        manifest = json.loads(archive.read("FINAL_REPORT_MANIFEST.json"))
        assert set(names) == {r["path"] for r in manifest["files"]} | {"FINAL_REPORT_MANIFEST.json"}
    else:
        manifest = json.loads((root / "FINAL_REPORT_MANIFEST.json").read_text())
    total_bytes = 0
    for entry in manifest["files"]:
        name = entry["path"]
        path = PurePosixPath(name)
        assert not path.is_absolute() and ".." not in path.parts and "\\" not in name and ":" not in name
        if root:
            target = (root / name).resolve()
            assert target.is_relative_to(root)
            stream = target.open("rb")
        else:
            stream = archive.open(name)
        digest = hashlib.sha256(); size = 0
        with stream:
            for block in iter(lambda: stream.read(1024*1024), b""):
                digest.update(block); size += len(block)
        assert size == entry["bytes"], name
        assert digest.hexdigest() == entry["sha256"], name
        total_bytes += size
    if archive:
        archive.close()
    result = {"status": "passed", "payload_files_checked": len(manifest["files"]),
              "uncompressed_bytes_checked": total_bytes, "hash_failures": 0}
    if args.receipt:
        args.receipt.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
