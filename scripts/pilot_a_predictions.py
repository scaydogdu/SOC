"""Offline predictions for verified, single-sentence Pilot A contexts.

The caller verifies packet hashes and row identities before invoking these adapters.
No human labels, rationales or model outputs beyond the input translations are used.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

from analysis.pilot_a import RULES
from soc.enforce.checker import Checker, NormativeRendering
from soc.enforce.lemmatizer import Span, TurkishStemLemmatizer
from soc.episode import Brief, Sentence
from soc.memory import ChunkOutput, Decision, DecisionRef, ForbiddenRendering
from soc.tasks.segmenter import BCP14


def prediction_revisions() -> dict[str, str]:
    """Pin source bytes even on a dirty checkout, including this adapter."""
    root = Path(__file__).resolve().parents[1]

    def fingerprint(*names: str) -> str:
        manifest = {
            name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in names
        }
        return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()

    shared = ("scripts/pilot_a_predictions.py", "soc/enforce/lemmatizer.py")
    return {
        "matcher": TurkishStemLemmatizer.__name__,
        "matcher_revision": fingerprint(*shared),
        "checker_revision": fingerprint(
            *shared,
            "soc/enforce/checker.py",
            "soc/episode.py",
            "soc/memory.py",
            "soc/tasks/segmenter.py",
            "analysis/pilot_a.py",
        ),
    }


def lemma_prediction(phrase: str, text: str, start: int, end: int) -> str:
    """Use original Unicode character offsets and require the exact marked span."""
    if not phrase.strip() or not 0 <= start < end <= len(text):
        raise ValueError("invalid lemma candidate")
    spans = TurkishStemLemmatizer().find(phrase, text)
    return "yes" if Span(start, end) in spans else "no"


def _sites(row: dict[str, Any]) -> frozenset[str] | None:
    ids = row.get("sentence_ids")
    return None if ids is None else frozenset(ids)


def _applies(sentence: Sentence, item: Decision | ForbiddenRendering) -> bool:
    if item.sentence_ids is not None and sentence.id not in item.sentence_ids:
        return False
    keys = item.scope_keys.intersection(sentence.scope_keys)
    # The checker handles modal-only non-lexical decisions through the brief.
    return bool(keys) and not (
        isinstance(item, Decision)
        and item.kind == "non_lexical"
        and all(BCP14.fullmatch(key) for key in keys)
    )


def checker_prediction(context: dict[str, Any], rule: str) -> str:
    """Score only the requested rule. A skipped check has no compliance evidence."""
    if rule not in RULES or rule != context["rule"] or len(context["source"]) != 1:
        raise ValueError("expected one Pilot A sentence bound to the requested rule")
    sentence = Sentence.model_validate(context["source"][0])
    output = ChunkOutput.model_validate(context["output"])
    brief = Brief.model_validate(context["brief"])
    decisions = [
        Decision(
            ref=DecisionRef(row["decision_id"], row["version"]),
            value=row["rendering"],
            kind=row["kind"],
            scope_keys=frozenset(row["scope_keys"]),
            sentence_ids=_sites(row),
            brief_clause_ids=tuple(row.get("brief_clause_ids", ())),
            strength=row.get("strength", "must"),
        )
        for row in context["decisions"]
    ]
    forbidden = [
        ForbiddenRendering(
            decision_id=row["decision_id"],
            rendering=row["rendering"],
            scope_keys=frozenset(row["scope_keys"]),
            sentence_ids=_sites(row),
            strength=row.get("strength", "must"),
        )
        for row in context["forbidden"]
    ]
    if rule != "ids":
        aligned = [s for s in output.sentences if s.sentence_id == sentence.id]
        if (
            len(aligned) != 1
            or sentence.translatable == (rule == "verbatim")
            or (rule == "bcp14" and not BCP14.search(sentence.reading_text))
            or (rule == "term" and not any(_applies(sentence, d) for d in decisions))
            or (
                rule == "forbidden"
                and not any(_applies(sentence, f) for f in forbidden)
            )
        ):
            return "unknown"

    findings = Checker().check(
        [sentence],
        output,
        brief,
        decisions=decisions,
        forbidden=forbidden,
        normative=[NormativeRendering(**row) for row in context["normative_overrides"]],
    )
    statuses = {finding.status for finding in findings if finding.rule == rule}
    if "violation" in statuses:
        return "violation"
    if statuses & {"unknown", "unverified"} or (
        rule in {"term", "forbidden"} and any(f.rule == "rule" for f in findings)
    ):
        return "unknown"
    return "compliant"
