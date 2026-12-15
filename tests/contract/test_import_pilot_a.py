import csv
import hashlib
import io
import json
import stat
import sys
from pathlib import Path
from zipfile import ZIP_STORED, BadZipFile, ZipFile, ZipInfo

import pytest

from scripts import import_pilot_a as intake
from scripts import score_pilot_a as scoring

CHECKER = "checker-labels.csv"
LEMMA = "lemma-labels.csv"
CTX = "contexts/sample-term.json"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def rows(data):
    return list(csv.DictReader(io.StringIO(data.decode(), newline="")))


def write_zip(path, files, extra=None):
    with ZipFile(path, "w", ZIP_STORED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
        if extra:
            archive.writestr(extra, b"not a worksheet")


@pytest.fixture
def packet(tmp_path, monkeypatch):
    base = tmp_path / "trusted"
    (base / "contexts").mkdir(parents=True)
    files = {p.name: p.read_bytes() for p in Path("docs/pilot-a").glob("*.csv")}
    for name in (CHECKER, LEMMA):
        fields = next(csv.reader([files[name].decode().strip()]))
        item = dict.fromkeys(fields, "")
        item.update(pair_id="sample", review_status="draft", origin="constructed")
        if name == CHECKER:
            item.update(
                episode_id="pilot",
                episode_revision="a" * 64,
                sentence_id="S1",
                source_text="First line\r\nsecond line ",
                translation_text="Örnek",
                rule="term",
                context_ref=CTX,
            )
            second = dict(item, rule="ids", context_ref="contexts/sample-ids.json")
            for row in (item, second):
                files[row["context_ref"]] = json.dumps(row).encode()
            files[name] = encode([item, second])
        else:
            item.update(
                occurrence_id="L1",
                phrase="örnek",
                text="Örneği",
                start="0",
                end="6",
                surface="Örneği",
            )
            files[name] = encode([item])
    for name, data in files.items():
        (base / name).write_bytes(data)
    (base / "README.md").write_bytes(b"fixture")
    index = "".join(
        f"{sha(p.read_bytes())}  {p.relative_to(base)}\n"
        for p in sorted(base.rglob("*"))
        if p.is_file()
    ).encode()
    (base / "SHA256SUMS").write_bytes(index)
    monkeypatch.setattr(intake, "PACKET_SHA256", sha(index))
    return base, tmp_path / "checkpoint.zip", tmp_path / "out", files


def test_blank_checkpoint_is_not_approval_and_preserves_sources(packet):
    base, archive, output, files = packet
    write_zip(archive, files)
    saved = archive.read_bytes()
    receipt = intake.import_worksheet(base, archive, output)
    assert receipt == json.loads((output / "receipt.json").read_bytes())
    assert receipt["worksheet_sha256"] == sha(saved)
    assert receipt["packet_index_sha256"] == sha((base / "SHA256SUMS").read_bytes())
    assert not receipt["instrument_readiness_certified"]
    assert not receipt["annotator_identity_authenticated"]
    for name, data in files.items():
        assert data == (output / name).read_bytes() == (base / name).read_bytes()
    assert archive.read_bytes() == saved
    assert all(
        sha((output / name).read_bytes()) == h for name, h in receipt["files"].items()
    )
    assert all(
        stat.S_IMODE(p.stat().st_mode) == (0o700 if p.is_dir() else 0o600)
        for p in [output, *output.rglob("*")]
    )
    assert receipt["progress"][CHECKER]["draft"] == 2
    assert receipt["progress"][LEMMA]["binary"] == 0
    with pytest.raises(ValueError):
        intake.import_worksheet(base, archive, output)
    assert json.loads((output / "receipt.json").read_bytes()) == receipt


def test_partial_review_import_keeps_every_human_field_and_counts_unknowns(packet):
    base, archive, output, files = packet
    checks = rows(files[CHECKER])
    lemmas = rows(files[LEMMA])
    checks[0].update(
        gold_label="unknown",
        annotator="A",
        review_status="reviewed",
        rationale="Needs context",
    )
    checks[1].update(gold_label="violation", rationale="Draft only")
    lemmas[0].update(
        expected_match="yes",
        annotator="B",
        review_status="adjudicated",
        rationale='İki, "söz"\nnext',
    )
    files[CHECKER] = encode(checks[::-1])
    files[LEMMA] = encode(lemmas)
    write_zip(archive, files)
    receipt = intake.import_worksheet(base, archive, output)
    assert receipt["progress"][CHECKER] == dict(
        reviewed=1, adjudicated=0, draft=1, binary=0, unknown=1
    )
    assert receipt["progress"][LEMMA]["binary"] == 1
    assert rows((output / LEMMA).read_bytes()) == lemmas
    summary = json.loads((output / "summary.json").read_bytes())
    assert summary["checker"]["distinct_reviewed_pairs"] == 0
    assert summary["lemma"]["distinct_reviewed_occurrences"] == 1
    assert summary["lemma"]["by_matcher_and_revision"][0]["accuracy"] is None


@pytest.mark.parametrize(
    "case",
    [
        "bad_label",
        "status",
        "missing_reviewer",
        "missing_reason",
        "missing_label",
        "duplicate_row",
        "unexpected_id",
        "missing_row",
        "changed_space",
        "wrong_context",
        "wrong_offset",
        "prediction",
        "header",
        "zip_member",
        "template",
        "base",
        "base_rehashed",
        "lost_member",
        "malformed",
        "bad_utf8",
    ],
)
def test_reject_drift_before_writing(packet, case):
    base, archive, output, files = packet
    checks = rows(files[CHECKER])
    lemma = rows(files[LEMMA])
    checks[0].update(
        review_status="reviewed",
        gold_label="compliant",
        annotator="A",
        rationale="Reason",
    )
    if case == "duplicate_row":
        checks[1] = checks[0]
    elif case == "missing_row":
        checks.pop()
    elif case == "wrong_offset":
        lemma[0]["start"] = "2"
    elif case == "bad_label":
        lemma[0]["expected_match"] = "compliant"
    elif case == "prediction":
        lemma[0]["predicted_match"] = "no"
    elif case == "zip_member":
        files[CTX] = b"wrong content"
    elif case == "template":
        files["model-runs.csv"] += b"activity\n"
    elif case == "lost_member":
        del files[CTX]
    elif case in ("base", "base_rehashed"):
        (base / "README.md").write_text("changed")
        if case == "base_rehashed":
            index = base / "SHA256SUMS"
            index.write_text(
                index.read_text().replace(sha(b"fixture"), sha(b"changed"))
            )
    elif case not in ("header", "malformed", "bad_utf8"):
        checks[0].update(
            {
                "status": dict(review_status="accepted"),
                "missing_reviewer": dict(annotator=" "),
                "missing_reason": dict(rationale=" "),
                "missing_label": dict(gold_label=""),
                "unexpected_id": dict(pair_id="other"),
                "changed_space": dict(source_text=checks[0]["source_text"].strip()),
                "wrong_context": dict(context_ref=checks[1]["context_ref"]),
            }[case]
        )
    files[CHECKER] = encode(checks)
    files[LEMMA] = encode(lemma)
    if case == "header":
        files[CHECKER] = files[CHECKER].replace(b"pair_id", b"rule", 1)
    if case == "malformed":
        files[CHECKER] += b'"open'
    if case == "bad_utf8":
        files[LEMMA] += b"\xff"
    write_zip(archive, files)
    with pytest.raises((ValueError, csv.Error)):
        intake.import_worksheet(base, archive, output)
    assert not output.exists()


@pytest.mark.parametrize(
    "name",
    [
        "../escape",
        "/absolute",
        "contexts/../../escape",
        r"..\escape",
        "contexts/",
        "unexpected.csv",
    ],
)
def test_zip_names_never_extracted(packet, name):
    base, archive, output, files = packet
    write_zip(archive, files, name)
    with pytest.raises(ValueError):
        intake.import_worksheet(base, archive, output)
    assert not output.exists()
    assert not (output.parent / "escape").exists()


def test_duplicate_link_large_and_corrupt_archives(packet, monkeypatch):
    base, archive, output, files = packet
    with pytest.warns(UserWarning, match="Duplicate"):
        write_zip(archive, files, CTX)
    with pytest.raises(ValueError):
        intake.import_worksheet(base, archive, output)
    link = ZipInfo(CTX)
    link.external_attr = (stat.S_IFLNK | 0o600) << 16
    files[link] = files.pop(CTX)
    write_zip(archive, files)
    with pytest.raises(ValueError, match="unsafe"):
        intake.import_worksheet(base, archive, output)
    archive.write_bytes(b"not a ZIP")
    with pytest.raises(BadZipFile):
        intake.import_worksheet(base, archive, output)
    monkeypatch.setattr(intake, "MAX_BYTES", 2000)
    archive.write_bytes(b"z" * 2001)
    with pytest.raises(ValueError, match="bounded"):
        intake.import_worksheet(base, archive, output)
    assert not output.exists()


def test_zip_envelope_and_links_are_rejected(packet):
    base, archive, output, files = packet
    write_zip(archive, files)
    original = archive.read_bytes()
    for bad in (b"prefix" + original, original + b"trailing data"):
        archive.write_bytes(bad)
        with pytest.raises(BadZipFile):
            intake.import_worksheet(base, archive, output)
    archive.write_bytes(original)
    linked = output.parent / "alias"
    linked.symlink_to(archive)
    with pytest.raises(ValueError):
        intake.import_worksheet(base, linked, output)
    (base / "extra").symlink_to(archive)
    with pytest.raises(ValueError, match="linked packet"):
        intake.import_worksheet(base, archive, output)
    assert not output.exists()


def test_private_paths_and_cleanup_on_failure(packet, monkeypatch):
    base, archive, output, files = packet
    write_zip(archive, files)
    for forbidden in (base / "output", intake.REPOSITORY / "cannot-import"):
        with pytest.raises(ValueError):
            intake.import_worksheet(base, archive, forbidden)

    def fail(_):
        raise ValueError("synthetic")

    monkeypatch.setattr(intake, "summarize", fail)
    with pytest.raises(ValueError, match="synthetic"):
        intake.import_worksheet(base, archive, output)
    assert not output.exists()


def test_cli_rejects_invalid_input_without_echoing_cells(packet, monkeypatch, capsys):
    base, archive, output, files = packet
    files[LEMMA] += b"PRIVATE_SENTINEL"
    write_zip(archive, files)
    monkeypatch.setattr(
        sys, "argv", ["import_pilot_a", str(base), str(archive), str(output)]
    )
    with pytest.raises(SystemExit):
        intake.main()
    assert "PRIVATE_SENTINEL" not in capsys.readouterr().err


def test_score_only_after_all_decisions_and_preserve_unknowns(packet, monkeypatch):
    base, archive, output, files = packet
    write_zip(archive, files)
    note = "Synthetic adoption in bulk"
    with pytest.raises(intake.IntakeError, match="unreviewed drafts"):
        scoring.score_worksheet(base, archive, output, reference_note=note)
    assert not output.exists()

    fields = dict(annotator="A", review_status="reviewed", rationale="Proposed")
    checks = rows(files[CHECKER])
    checks[0].update(**fields, gold_label="unknown")
    checks[1].update(**fields, gold_label="violation")
    files[CHECKER] = encode(checks)
    lemmas = rows(files[LEMMA])
    lemmas[0].update(**fields, expected_match="yes")
    files[LEMMA] = encode(lemmas)
    write_zip(archive, files)
    saved = archive.read_bytes()
    monkeypatch.setattr(scoring, "checker_prediction", lambda *_: "compliant")
    receipt = scoring.score_worksheet(base, archive, output, reference_note=note)
    assert receipt["reference_note"] == note
    assert receipt["worksheet_sha256"] == sha(saved)
    assert archive.read_bytes() == saved
    assert all(
        sha((output / name).read_bytes()) == digest
        for name, digest in receipt["files"].items()
    )
    for old, new in zip(checks, rows((output / CHECKER).read_bytes()), strict=True):
        assert {k for k in old if old[k] != new[k]} == {
            "checker_revision",
            "checker_label",
        }
    differences = json.loads((output / "differences.json").read_bytes())
    assert [d["scorable"] for d in differences[CHECKER]] == [False, True]
    assert differences[LEMMA] == []
    summary = json.loads((output / "summary.json").read_bytes())
    metrics = {r["rule"]: r for r in summary["checker"]["by_rule_and_revision"]}
    assert metrics["term"]["unresolved_gold"] == 1
    assert metrics["term"]["recall"] is None
    assert metrics["ids"]["fn"] == 1
    assert summary["lemma"]["by_matcher_and_revision"][0]["correct"] == 1
    with pytest.raises(intake.IntakeError, match="fresh private directory"):
        scoring.score_worksheet(base, archive, output, reference_note=note)
