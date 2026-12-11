import hashlib
import json
import shutil
import stat
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

import pytest

from eval.author_review import package_fingerprint
from eval.episode import validate
from eval.review_packet import FILENAME, main, prepare
from scripts.check_private_content import leaks
from soc.episode import load_runtime
from tests.contract.test_private_episodes import private_package as private_package

TOY = Path("data/episodes/toy")


@pytest.fixture
def packet_episode(tmp_path, monkeypatch):
    root = tmp_path / "private"
    monkeypatch.setenv("SOC_PRIVATE_EPISODES_ROOT", str(root))
    public = tmp_path / "episode"
    shutil.copytree(TOY, public)
    seeds = public / "seeds.jsonl"
    rows = [json.loads(line) for line in seeds.read_text().splitlines()]
    rows[0]["expected_answer"] = (
        'CANARY_PRIVATE <script src="https://example.invalid/x"> & "quote"'
    )
    seeds.write_text("".join(json.dumps(row) + "\n" for row in rows))
    manifest = json.loads((public / "manifest.json").read_text())
    manifest["sha256"]["seeds.jsonl"] = hashlib.sha256(seeds.read_bytes()).hexdigest()
    (public / "manifest.json").write_text(json.dumps(manifest))
    return public, root


def test_private_review_packet_has_source_context_and_escaped_proposals_without_networks(
    packet_episode,
):
    public, root = packet_episode
    before = {p.name: p.read_bytes() for p in public.iterdir()}
    packet = prepare([public])
    page = packet.read_text()
    episode = validate(public)
    assert packet.is_relative_to(root)
    assert packet.name == FILENAME
    assert packet.stat().st_mode & 0o777 == 0o600
    assert packet.parent.stat().st_mode & 0o777 == 0o700
    assert package_fingerprint(episode) in page
    assert "CANARY_PRIVATE &lt;script" in page
    assert "<script" not in page
    assert all(seed.id in page for seed in episode.seeds)
    assert all(preference.id in page for preference in episode.hidden.preferences)
    assert all(entry.decision_id in page for entry in episode.affected)
    assert "Source context" in page and "Referenced public clauses" in page
    assert "Repair earlier uses" in page and "Apply to later uses" in page
    assert "Full source and chunk map" in page
    assert all(sentence.id in page for sentence in episode.runtime.source)
    assert "no author approval" in page and "read-only" in page
    assert "calibration label" in page and "independent pre-check" in page
    assert before == {p.name: p.read_bytes() for p in public.iterdir()}
    assert str(packet) not in load_runtime(public).model_dump_json()
    assert leaks([f"unexpected/{packet.name}"]) == [f"unexpected/{packet.name}"]

    class Offline(HTMLParser):
        def handle_starttag(self, tag, attrs):
            assert tag not in {"script", "link", "img", "iframe", "form", "input"}
            for key, value in attrs:
                assert key not in {"src", "srcset", "action"}
                if key == "href":
                    assert value.startswith("#")

    Offline().feed(page)
    assert "url(" not in page and "@import" not in page


def test_packet_snapshots_are_deterministic_private_and_refuse_edited_or_stale_content(
    packet_episode,
):
    public, _ = packet_episode
    first = prepare([public])
    original = first.read_bytes()
    timestamp = first.stat().st_mtime_ns
    assert prepare([public]) == first
    assert first.stat().st_mtime_ns == timestamp
    assert prepare([public], check=first) == first
    first.write_bytes(b"CANARY_PRIVATE_EDIT")
    with pytest.raises(ValueError, match="edited; existing file preserved"):
        prepare([public])
    assert first.read_bytes() == b"CANARY_PRIVATE_EDIT"
    first.write_bytes(original)
    seeds = public / "seeds.jsonl"
    seeds.write_bytes(seeds.read_bytes().replace(b":", b": "))
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        prepare([public])
    manifest = json.loads((public / "manifest.json").read_text())
    manifest["sha256"]["seeds.jsonl"] = hashlib.sha256(seeds.read_bytes()).hexdigest()
    (public / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="differs from current sealed packages"):
        prepare([public], check=first)
    second = prepare([public])
    assert second != first and first.read_bytes() == original
    assert prepare([public], check=second) == second


def test_packet_rejects_duplicate_packages_and_outputs_or_symlinks_outside_private_root(
    packet_episode, tmp_path
):
    public, root = packet_episode
    with pytest.raises(ValueError, match="nonempty unique"):
        prepare([])
    with pytest.raises(ValueError, match="nonempty unique"):
        prepare([public, public])
    outside = tmp_path / "outside"
    outside.mkdir()
    root.mkdir()
    linked = root / "review-packets"
    linked.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="isolated private root"):
        prepare([public])
    linked.unlink()
    packet = prepare([public])
    for bad in (outside / FILENAME, root / "absent.html"):
        with pytest.raises(ValueError):
            prepare([public], check=bad)
    alias = root / "alias.html"
    alias.symlink_to(packet)
    with pytest.raises(ValueError, match="without symlinks"):
        prepare([public], check=alias)
    assert stat.S_ISREG(packet.stat().st_mode)


def test_private_review_packet_cli_never_prints_proposals_or_records_approval(
    packet_episode, monkeypatch, capsys
):
    public, root = packet_episode
    monkeypatch.setattr("sys.argv", ["review_packet", str(public)])
    assert main() == 0
    output = capsys.readouterr().out
    assert "CANARY_PRIVATE" not in output and "unrecorded" in output
    packet = next(root.rglob(FILENAME))
    monkeypatch.setattr(
        "sys.argv", ["review_packet", str(public), "--check", str(packet)]
    )
    assert main() == 0
    assert "CANARY_PRIVATE" not in capsys.readouterr().out
    (public / "seeds.jsonl").write_text("CANARY_PRIVATE_INVALID")
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    assert "CANARY_PRIVATE" not in capsys.readouterr().err


def test_packet_accepts_multiple_packages_in_stable_order(packet_episode, tmp_path):
    public, _ = packet_episode
    other = tmp_path / "second"
    shutil.copytree(TOY, other)
    first = prepare([other, public])
    assert prepare([public, other]) == first
    assert "2 packages" in unescape(first.read_text())


def test_private_review_packet_retains_notices_and_refuses_symlinked_notice(
    private_package, tmp_path
):
    public, _ = private_package
    notice = public / "RFC_NOTICE.txt"
    notice.write_text('Copyright source notice CANARY_NOTICE <script> & "quote"')
    packet = prepare([public])
    assert "Retained source notice" in packet.read_text()
    assert "CANARY_NOTICE &lt;script&gt; &amp; &quot;quote&quot;" in packet.read_text()
    assert prepare([public], check=packet) == packet
    notice.unlink()
    elsewhere = tmp_path / "notice.txt"
    elsewhere.write_text("source notice")
    notice.symlink_to(elsewhere)
    with pytest.raises(ValueError, match="RFC_NOTICE.txt must be a regular file"):
        prepare([public])
