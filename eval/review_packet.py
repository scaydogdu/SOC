"""Prepare a private, read-only author review aid from sealed episode proposals."""

import argparse
import hashlib
import html
import json
import os
from collections.abc import Mapping, Sequence
from pathlib import Path

from eval.author_review import package_fingerprint
from eval.episode import FullEpisode, validate
from eval.private import private_root
from soc.episode import Sentence

FILENAME = (
    "author-label-review.html"  # Covered by the existing tracked-file leak guard.
)
STYLE = """body{font:17px/1.55 system-ui,sans-serif;color:#18313b;background:#f2f4f3;margin:0}main{max-width:1100px;margin:auto;padding:28px}section,article,details{background:white;border:1px solid #cbd5d5;border-radius:8px;margin:16px 0;padding:18px}h1,h2,h3{line-height:1.25}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:14px;background:#f0f4f4;padding:12px}.source{border-left:4px solid #537b88;padding:8px 14px}.proposal{border-left:4px solid #b77828;padding:8px 14px;white-space:pre-wrap;overflow-wrap:anywhere}code{overflow-wrap:anywhere}a{color:#164f70}.notice{background:#fff2db;padding:16px}.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px;min-width:0}.pair>*{min-width:0}@media(max-width:700px){main{padding:12px}.pair{grid-template-columns:1fr}}"""


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def record(value: object) -> str:
    return (
        "<pre>"
        + esc(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2))
        + "</pre>"
    )


def context(source: Mapping[str, Sentence], ids: Sequence[str]) -> str:
    return "".join(
        '<p class="source"><code>'
        + esc(sid)
        + "</code><br>"
        + esc(source[sid].reading_text)
        + "</p>"
        for sid in ids
    )


def render(
    packages: Sequence[tuple[str, FullEpisode]],
    *,
    notices: Mapping[str, str] | None = None,
) -> str:
    """Private content is escaped; this pure renderer performs no I/O."""
    bindings = {name: package_fingerprint(episode) for name, episode in packages}
    body = '<p class="notice">PRIVATE — unreviewed proposals. This read-only page records no author approval, calibration label, independent pre-check or pilot acceptance. Do not publish it or supply it to workers or judges. Edit the canonical episode files, reseal and generate a new snapshot after changes.</p>'
    body += "<p>Package fingerprints bind this aid to the sealed manifests. Use the packet check command to verify that this snapshot still matches the current files. Reading or opening it does not complete review.</p>"
    body += f"<p>{len(packages)} packages · {sum(len(e.seeds) for _, e in packages)} seed proposals · {sum(len(e.hidden.preferences) for _, e in packages)} preferences · {sum(len(e.affected) for _, e in packages)} affected entries.</p>"
    body += (
        "<details><summary>Sealed package fingerprints</summary>"
        + record(bindings)
        + "</details>"
    )
    body += (
        '<nav aria-label="Episodes"><ul>'
        + "".join(
            f'<li><a href="#episode-{i}">{esc(name)}</a></li>'
            for i, (name, _) in enumerate(packages)
        )
        + "</ul></nav>"
    )
    for i, (name, episode) in enumerate(packages):
        source = {row.id: row for row in episode.runtime.source}

        body += f'<section id="episode-{i}"><h2>{esc(name)}</h2><p>Sealed package fingerprint: <code>{esc(bindings[name])}</code></p>'
        if notice := (notices or {}).get(name):
            body += (
                "<details><summary>Retained source notice</summary><pre>"
                + esc(notice)
                + "</pre></details>"
            )
        body += (
            "<details><summary>Public brief and event schedule</summary>"
            + record(
                {
                    "brief": episode.runtime.brief.model_dump(mode="json"),
                    "events": episode.runtime.events.model_dump(mode="json"),
                }
            )
            + "</details>"
        )
        chunks = {
            sid: position
            for position, chunk in enumerate(episode.runtime.events.chunks, 1)
            for sid in chunk.sentence_ids
        }
        body += "<details><summary>Full source and chunk map — check omitted sites too</summary>"
        for sentence in episode.runtime.source:
            body += (
                "<p>Chunk "
                + esc(chunks[sentence.id])
                + " · "
                + esc(sentence.id)
                + (
                    " · translatable"
                    if sentence.translatable
                    else " · verbatim / non-translatable"
                )
                + "</p><pre>"
                + esc(sentence.reading_text if sentence.translatable else sentence.text)
                + "</pre>"
            )
        body += "</details>"
        body += "<h3>Seed proposals — review every expected answer</h3>"
        for seed in episode.seeds:
            body += (
                "<article><h3>"
                + esc(seed.id)
                + "</h3><p>Proposed category: "
                + esc(seed.correctness)
                + "; type: "
                + esc(seed.type)
                + (
                    " · "
                    + esc(seed.target.focus)
                    + " · "
                    + esc(seed.target.source_phrase)
                    if seed.target is not None
                    else ""
                )
                + '</p><div class="pair"><div><h4>Source context</h4>'
                + context(source, seed.sentence_ids)
                + '</div><div><h4>Proposed expected answer</h4><p class="proposal">'
                + esc(seed.expected_answer)
                + "</p></div></div><p>Author task: verify force, negation, conditions and scope; correct or remove this proposal in seeds.jsonl.</p></article>"
            )
        body += "<h3>Private preference proposals and question aliases</h3>"
        clauses = {
            c.id: c.text
            for c in [
                *episode.runtime.brief.clauses,
                *episode.runtime.events.brief_change.clauses,
            ]
        }
        for preference in episode.hidden.preferences:
            body += (
                "<article><h3>"
                + esc(preference.id)
                + "</h3>"
                + record(preference.model_dump(mode="json"))
                + "<h4>Referenced public clauses</h4>"
                + record({cid: clauses[cid] for cid in preference.brief_clause_ids})
                + "<p>Author task: verify that the preference is intended and aliases are appropriate; edit hidden.yaml.</p></article>"
            )
        body += "<h3>Affected-set proposals</h3>"
        for entry in episode.affected:
            approvals = [
                r.model_dump(mode="json")
                for r in episode.runtime.events.approvals
                if r.decision_id == entry.decision_id
            ]
            revisions = [
                r.model_dump(mode="json")
                for r in episode.runtime.events.brief_change.revisions
                if r.decision_id == entry.decision_id
            ]
            body += (
                "<article><h3>"
                + esc(entry.decision_id)
                + "</h3><details><summary>Public approval and revision</summary>"
                + record({"approvals": approvals, "revisions": revisions})
                + "</details>"
            )
            for label, sites in (
                ("Repair earlier uses", entry.repair),
                ("Apply to later uses", entry.apply),
            ):
                body += "<h4>" + label + "</h4>"
                for site in sites:
                    body += (
                        "<p>Chunk "
                        + esc(site.chunk)
                        + "</p>"
                        + context(source, [site.sentence_id])
                    )
            body += "<p>Author task: verify included and excluded sites against the revision; edit affected.jsonl.</p></article>"
        body += (
            "<details><summary>Private planted-error metadata, if supplied</summary>"
            + record([r.model_dump(mode="json") for r in episode.hidden.planted_errors])
            + "<p>Do not infer a planted-error share or plan from this page. The approved pilot-evidence gate still applies.</p></details></section>"
        )
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><title>Private episode author review</title><style>'
        + STYLE
        + "</style></head><body><main><h1>Private episode author review</h1>"
        + body
        + "</main></body></html>"
    )


def _safe_path(path: Path, root: Path) -> None:
    path = path.absolute()
    if (
        not path.is_relative_to(root)
        or not path.resolve().is_relative_to(root)
        or any(
            p.is_symlink()
            for p in (path, *path.parents)
            if p != root and p.is_relative_to(root)
        )
    ):
        raise ValueError(
            "review packet must remain in the isolated private root without symlinks"
        )


def prepare(directories: Sequence[Path], *, check: Path | None = None) -> Path:
    if not directories or len({d.name for d in directories}) != len(directories):
        raise ValueError("review packets require nonempty unique episode package names")
    packages = [
        (d.name, validate(d)) for d in sorted(directories, key=lambda d: d.name)
    ]
    notices = {}
    for directory in directories:
        notice = directory / "RFC_NOTICE.txt"
        if notice.is_symlink():
            raise ValueError(
                f"package {directory.name}: RFC_NOTICE.txt must be a regular file"
            )
        if notice.is_file():
            notices[directory.name] = notice.read_text(encoding="utf-8")
    payload = render(packages, notices=notices).encode("utf-8")
    root = private_root()
    target = root / "review-packets" / hashlib.sha256(payload).hexdigest() / FILENAME
    _safe_path(target, root)
    if check is not None:
        _safe_path(check, root)
        if not check.is_file() or check.read_bytes() != payload:
            raise ValueError(
                "private review packet differs from current sealed packages; generate a new snapshot"
            )
        return check
    target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    if target.exists():
        if target.read_bytes() != payload:
            raise ValueError(
                "private review packet was edited; existing file preserved"
            )
        return target
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as output:
        output.write(payload)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episodes", type=Path, nargs="+")
    parser.add_argument(
        "--check",
        type=Path,
        help="Verify a private snapshot against the current sealed packages",
    )
    args = parser.parse_args()
    try:
        target = prepare(args.episodes, check=args.check)
    except (ValueError, OSError):
        # Do not echo authored values, parser inputs or unexpected file contents.
        parser.exit(
            1,
            "Private review packet failed; check package sealing and private snapshot paths. No approval recorded.\n",
        )
    print(f"Private review snapshot: {target}")
    print("Author review, calibration and pilot acceptance remain unrecorded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
