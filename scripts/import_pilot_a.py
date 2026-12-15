"""Import a private Pilot A “Save both” ZIP without inferring labels or readiness.

Run python -m scripts.import_pilot_a PACKET WORKSHEET.zip NEW_PRIVATE_DIRECTORY
with the original expanded-review-20261215-scope folder as PACKET.
"""

import argparse
import csv
import hashlib
import io
import json
import os
import shutil
import stat
from collections import Counter
from pathlib import Path
from zipfile import ZIP_STORED, BadZipFile, ZipFile

from analysis.pilot_a import REVIEWED, summarize
from eval.private import REPOSITORY

# Digest of the independently verified packet index, never supplied by the ZIP.
PACKET_SHA256 = "f7088d9beea71e8e0d74650db33bb5769291ba8f396ffbe07a27c668e68105cc"
MAX_BYTES = 26 * 1024 * 1024
SHEETS = {
    "checker-labels.csv": (
        ("pair_id", "rule"),
        "gold_label",
        {"violation", "compliant"},
    ),
    "lemma-labels.csv": (("occurrence_id",), "expected_match", {"yes", "no"}),
}


class IntakeError(ValueError):
    """A safe diagnostic without source text or human judgments."""


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise IntakeError("expected a bounded regular file")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise IntakeError("file too large")
    return data


def _base(packet):
    index = _read(packet / "SHA256SUMS")
    if _sha(index) != PACKET_SHA256:
        raise IntakeError("unexpected Pilot A packet index")
    expected = {}
    for line in index.decode().splitlines():
        digest, name = line.split("  ", 1)
        expected[name] = digest
    files = {}
    for path in packet.rglob("*"):
        if path.is_symlink():
            raise IntakeError("linked packet member")
        if path.is_dir() or path == packet / "SHA256SUMS":
            continue
        name = path.relative_to(packet).as_posix()
        if name not in expected:
            raise IntakeError("unexpected packet member")
        data = _read(path)
        if _sha(data) != expected.pop(name):
            raise IntakeError("packet content changed")
        if (
            name in SHEETS
            or name in {"model-runs.csv", "retrieval-trials.csv"}
            or name.startswith("contexts/")
        ):
            files[name] = data
    if expected:
        raise IntakeError("packet member missing")
    return files


def _progress(name, original, imported):
    identity, label, valid = SHEETS[name]
    mutable = {label, "annotator", "review_status", "rationale"}

    def read(data):
        return csv.reader(io.StringIO(data.decode(), newline=""), strict=True)

    baseline, incoming = read(original), read(imported)
    header = next(baseline)
    if next(incoming, None) != header:
        raise IntakeError("worksheet header changed")

    def key(row):
        return tuple(row[field] for field in identity)

    expected = {}
    for cells in baseline:
        row = dict(zip(header, cells, strict=True))
        expected[key(row)] = row
    counts = Counter()
    for cells in incoming:
        if len(cells) != len(header) or any("\0" in field for field in cells):
            raise IntakeError("malformed worksheet row")
        row = dict(zip(header, cells, strict=True))
        old = expected.pop(key(row), None)
        if old is None or any(row[f] != old[f] for f in old.keys() - mutable):
            raise IntakeError("duplicate, unknown or altered worksheet item")
        status, decision = row["review_status"], row[label]
        if (
            status not in REVIEWED | {"draft"}
            or decision not in valid | {"", "unknown"}
            or "\r" in row["annotator"]
            or "\n" in row["annotator"]
            or (
                status in REVIEWED
                and not (
                    decision and row["annotator"].strip() and row["rationale"].strip()
                )
            )
        ):
            raise IntakeError("invalid or incomplete human judgment")
        counts[status] += 1
        if status in REVIEWED:
            counts["unknown" if decision == "unknown" else "binary"] += 1
    if expected:
        raise IntakeError("incomplete worksheet inventory")
    return {
        field: counts[field]
        for field in ("draft", "reviewed", "adjudicated", "binary", "unknown")
    }


def _validate(data, files):
    # The worksheet writes uncompressed regular files. Never extract archive paths.
    progress = {}
    if not data.startswith(b"PK\x03\x04") or data[-22:-18] != b"PK\x05\x06":
        raise BadZipFile("expected a standalone worksheet ZIP")
    with ZipFile(io.BytesIO(data)) as archive:
        members = archive.infolist()
        if len(members) != len(files) or set(archive.namelist()) != files.keys():
            raise IntakeError("incorrect ZIP inventory")
        if sum(m.file_size for m in members) > MAX_BYTES:
            raise IntakeError("ZIP contents too large")
        for member in members:
            name = member.filename
            if (
                member.orig_filename != name
                or member.compress_type != ZIP_STORED
                or member.file_size != member.compress_size
                or member.flag_bits & ~0x800
                or stat.S_IFMT(member.external_attr >> 16) not in {0, stat.S_IFREG}
            ):
                raise IntakeError("unsafe or unsupported ZIP member")
            content = archive.read(member)
            if name in SHEETS:
                progress[name] = _progress(name, files[name], content)
                files[name] = content
            elif files[name] != content:
                raise IntakeError("worksheet context or measurement template changed")
    return progress


def _write(path, data):
    with os.fdopen(
        os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb"
    ) as output:
        output.write(data)


def _json(record):
    return (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()


def import_worksheet(packet, worksheet, destination):
    """Preserve one complete or partial checkpoint in a fresh, owner-only folder."""
    if packet.is_symlink() or destination.is_symlink():
        raise IntakeError("linked packet or destination")
    packet = packet.resolve(strict=True)
    destination = destination.resolve()
    if (
        destination.is_relative_to(REPOSITORY)
        or destination.is_relative_to(packet)
        or destination.exists()
    ):
        raise IntakeError("use a new private folder outside the packet and repository")
    files = _base(packet)
    data = _read(worksheet)
    progress = _validate(data, files)
    destination.mkdir(mode=0o700)
    try:
        (destination / "contexts").mkdir(mode=0o700)
        for name, contents in files.items():
            _write(destination / name, contents)
        files["summary.json"] = _json(summarize(destination))
        _write(destination / "summary.json", files["summary.json"])
        receipt = {
            "schema_version": 1,
            "packet_index_sha256": PACKET_SHA256,
            "worksheet_sha256": _sha(data),
            "files": {k: _sha(v) for k, v in files.items()},
            "progress": progress,
            "annotator_identity_authenticated": False,
            "instrument_readiness_certified": False,
        }
        _write(destination / "receipt.json", _json(receipt))
        return receipt
    except BaseException:
        shutil.rmtree(destination)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("worksheet", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        receipt = import_worksheet(args.packet, args.worksheet, args.destination)
    except IntakeError as error:
        parser.exit(1, f"Import failed. {error}\n")
    except (OSError, ValueError, BadZipFile, csv.Error, NotImplementedError):
        parser.exit(
            1,
            "Import failed. Check the trusted packet, original ZIP, labels and fresh destination.\n",
        )
    print(json.dumps(receipt["progress"], indent=2))


if __name__ == "__main__":
    main()
