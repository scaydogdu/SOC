"""Score a verified Pilot A worksheet offline, preserving the original checkpoint."""

import argparse
import csv
import io
import json
import shutil
from pathlib import Path
from zipfile import BadZipFile

from analysis.pilot_a import summarize
from eval.private import REPOSITORY
from scripts import import_pilot_a as intake
from scripts.pilot_a_predictions import (
    checker_prediction,
    lemma_prediction,
    prediction_revisions,
)


def _predict(name, files, revisions):
    # Preserve whitespace and line endings. Reading a stripped field can move a
    # marked span or lose the evidence for a verbatim check.
    reader = csv.DictReader(io.StringIO(files[name].decode(), newline=""), strict=True)
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=reader.fieldnames)
    writer.writeheader()
    identity, label, _ = intake.SHEETS[name]
    differences = []
    for position, row in enumerate(reader, 1):
        if name == "checker-labels.csv":
            context = json.loads(files[row["context_ref"]])
            prediction = checker_prediction(context, row["rule"])
            row.update(
                checker_revision=revisions["checker_revision"],
                checker_label=prediction,
            )
        else:
            start, end = int(row["start"]), int(row["end"])
            if row["text"][start:end] != row["surface"]:
                raise intake.IntakeError("lemma surface does not match its offsets")
            prediction = lemma_prediction(row["phrase"], row["text"], start, end)
            row.update(
                matcher=revisions["matcher"],
                matcher_revision=revisions["matcher_revision"],
                predicted_match=prediction,
            )
        if prediction != row[label] or prediction == "unknown":
            differences.append(
                {
                    "worksheet_position": position,
                    **{field: row[field] for field in identity},
                    "reference": row[label],
                    "prediction": prediction,
                    "scorable": "unknown" not in {prediction, row[label]},
                }
            )
        writer.writerow(row)
    files[name] = stream.getvalue().encode()
    return differences


def score_worksheet(packet, worksheet, destination, *, reference_note):
    """Validate all inputs before prediction and save a separate, private report."""
    if packet.is_symlink() or destination.is_symlink() or not reference_note.strip():
        raise intake.IntakeError("check packet, destination and reference provenance")
    packet = packet.resolve(strict=True)
    destination = destination.resolve()
    if (
        destination.is_relative_to(REPOSITORY)
        or destination.is_relative_to(packet)
        or destination.exists()
    ):
        raise intake.IntakeError(
            "use a fresh private directory outside the packet and repository"
        )
    files = intake._base(packet)
    data = intake._read(worksheet)
    progress = intake._validate(data, files)
    if any(counts["draft"] for counts in progress.values()):
        raise intake.IntakeError("unreviewed drafts remain in the worksheet")
    revisions = prediction_revisions()
    differences = {name: _predict(name, files, revisions) for name in intake.SHEETS}
    destination.mkdir(mode=0o700)
    try:
        (destination / "contexts").mkdir(mode=0o700)
        for name, content in files.items():
            intake._write(destination / name, content)
        if revisions != prediction_revisions():
            raise intake.IntakeError("prediction source changed during scoring")
        files["summary.json"] = intake._json(summarize(destination))
        files["differences.json"] = intake._json(differences)
        for name in ("summary.json", "differences.json"):
            intake._write(destination / name, files[name])
        receipt = {
            "packet_index_sha256": intake.PACKET_SHA256,
            "worksheet_sha256": intake._sha(data),
            "reference_note": reference_note,
            "progress": progress,
            "revisions": revisions,
            "scorer_sha256": intake._sha(Path(__file__).read_bytes()),
            "files": {name: intake._sha(content) for name, content in files.items()},
            "instrument_readiness_certified": False,
        }
        intake._write(destination / "score-receipt.json", intake._json(receipt))
        return receipt
    except BaseException:
        shutil.rmtree(destination)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("worksheet", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument(
        "--reference-note", required=True, help="How labels were obtained"
    )
    args = parser.parse_args()
    try:
        receipt = score_worksheet(
            args.packet,
            args.worksheet,
            args.destination,
            reference_note=args.reference_note,
        )
    except intake.IntakeError as error:
        parser.exit(1, f"Scoring failed. {error}\n")
    except (OSError, ValueError, BadZipFile, csv.Error, NotImplementedError, KeyError):
        parser.exit(
            1, "Scoring failed. Verify the source packet, ZIP and output directory.\n"
        )
    print("Scored Pilot A worksheet", receipt["worksheet_sha256"])


if __name__ == "__main__":
    main()
