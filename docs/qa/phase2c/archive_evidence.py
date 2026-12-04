"""Archive and verify original Phase 2C evidence before compacting visible arrays.

Run once after collection has stopped. Raw trial trees remain on disk. The
manifest binds exact original bytes; it is not a flight acceptance assertion.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = Path(__file__).resolve().parent / "evidence"
ARCHIVE = EVIDENCE / "RAW_EVIDENCE.tar.gz"
MANIFEST = EVIDENCE / "RAW_EVIDENCE_MANIFEST.json"
ARRAYS = {"records", "ground_truth_records", "wire_statuses", "mission_records",
          "drone_records", "safety_records", "native_records", "diagnostic_records",
          "contact_records", "samples"}


def digest(stream):
    value = hashlib.sha256()
    while block := stream.read(1024 * 1024):
        value.update(block)
    return value.hexdigest()


def main():
    if ARCHIVE.exists() or MANIFEST.exists():
        raise RuntimeError("Original archive/manifest already exists; never overwrite evidence")
    entries = []
    paths = sorted(path for path in EVIDENCE.rglob("*") if path.is_file())
    for path in paths:
        if path.is_symlink():
            raise RuntimeError("Regular evidence files required: " + str(path))
        with path.open("rb") as stream:
            sha = digest(stream)
        entries.append(dict(path=path.relative_to(EVIDENCE).as_posix(),
                            bytes=path.stat().st_size, sha256=sha))
    print(f"Archiving {len(paths)} files, {sum(e['bytes'] for e in entries)} bytes", flush=True)
    with tarfile.open(ARCHIVE, "w:gz", compresslevel=6) as archive:
        for path, entry in zip(paths, entries):
            archive.add(path, arcname=entry["path"], recursive=False)
    if ARCHIVE.stat().st_size >= 95 * 1024 * 1024:
        raise RuntimeError("Archive exceeds reviewable Git file limit; split before compaction")
    with tarfile.open(ARCHIVE, "r:gz") as archive:
        members = archive.getmembers()
        if [m.name for m in members] != [e["path"] for e in entries]:
            raise RuntimeError("Archive member inventory mismatch")
        for member, entry in zip(members, entries):
            stream = archive.extractfile(member)
            if not member.isfile() or stream is None:
                raise RuntimeError("Unexpected archive member")
            with stream:
                if member.size != entry["bytes"] or digest(stream) != entry["sha256"]:
                    raise RuntimeError("Archive readback mismatch: " + member.name)
    with ARCHIVE.open("rb") as stream:
        archive_sha = digest(stream)
    report = dict(archive=ARCHIVE.name, archive_bytes=ARCHIVE.stat().st_size,
                  archive_sha256=archive_sha, verified_readback=True,
                  original_file_count=len(entries), originals=entries, compacted=[])
    MANIFEST.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Ask Git which copies are visible; ignored raw live trees must stay intact.
    output = subprocess.check_output(["git", "ls-files", "-z", "--cached", "--others",
                                      "--exclude-standard", "--", str(EVIDENCE)], cwd=ROOT)
    originals = {entry["path"]: entry for entry in entries}
    for name in sorted(set(output.decode().strip("\0").split("\0"))):
        if not name:
            continue
        path = ROOT / name
        if path.name != "sitl.json" and not (path.name.startswith("clock-") and path.suffix == ".json"):
            continue
        relative = path.relative_to(EVIDENCE).as_posix()
        data = json.loads(path.read_text(encoding="utf-8"))
        removed = {}

        def compact(value, location="$"):
            if isinstance(value, dict):
                for key, child in value.items():
                    current = location + "." + key
                    if key in ARRAYS and isinstance(child, list) and len(child) > 20:
                        removed[current] = len(child)
                        value[key] = []
                    else:
                        compact(child, current)
            elif isinstance(value, list):
                for i, child in enumerate(value):
                    compact(child, f"{location}[{i}]")

        compact(data)
        if removed:
            data["raw_evidence"] = dict(archive=ARCHIVE.name, member=relative,
                                        original_sha256=originals[relative]["sha256"],
                                        archived_array_counts=removed)
            path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            report["compacted"].append(dict(path=relative, arrays=removed))
    MANIFEST.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("original_file_count", "archive_bytes",
                                                "archive_sha256", "verified_readback")}), flush=True)
    print(f"Compacted {len(report['compacted'])} visible copies; raw trees retained", flush=True)


if __name__ == "__main__":
    main()
