import re

import pytest

from scripts.pilot_a_predictions import (
    checker_prediction,
    lemma_prediction,
    prediction_revisions,
)


def context(rule, source, translation, *, translatable=True):
    return {
        "rule": rule,
        "source": [
            dict(
                id="x",
                section="1",
                text=source,
                reading_text=source.strip(),
                scope_keys=["token"],
                translatable=translatable,
            )
        ],
        "brief": {"clauses": [{"id": "B1", "text": "Use prescribed markers."}]},
        "output": {"sentences": [{"sentence_id": "x", "text": translation}]},
        "normative_overrides": [],
        "decisions": [],
        "forbidden": [],
    }


def test_identity_checks_cover_missing_duplicate_and_unexpected_ids():
    c = context("ids", "12", "13")
    assert checker_prediction(c, "ids") == "compliant"
    row = c["output"]["sentences"][0]
    for rows in ([], [row, row], [row, dict(row, sentence_id="other")]):
        c["output"]["sentences"] = rows
        assert checker_prediction(c, "ids") == "violation"
    c["rule"] = "numbers"
    assert checker_prediction(c, "numbers") == "violation"
    c["output"]["sentences"] = [row, row]
    assert checker_prediction(c, "numbers") == "unknown"


def test_numeric_and_verbatim_use_their_own_production_opportunities():
    c = context("numbers", "7 or 7", "7")
    assert checker_prediction(c, "numbers") == "violation"
    assert (
        checker_prediction(context("numbers", "word", "söz"), "numbers") == "compliant"
    )
    c = context("verbatim", " abc\n", "abc\n", translatable=False)
    assert checker_prediction(c, "verbatim") == "violation"
    c["output"]["sentences"][0]["text"] = " abc\n"
    assert checker_prediction(c, "verbatim") == "compliant"
    c["rule"] = "numbers"
    assert checker_prediction(c, "numbers") == "unknown"
    c["source"][0]["translatable"] = True
    c["rule"] = "verbatim"
    assert checker_prediction(c, "verbatim") == "unknown"


def test_normative_missing_mapping_override_and_conflict():
    c = context("bcp14", "MUST NOT", "yasaktır")
    assert checker_prediction(c, "bcp14") == "unknown"
    mapping = dict(keyword="MUST NOT", value="yasaktır", brief_clause_id="B1")
    c["normative_overrides"] = [mapping]
    assert checker_prediction(c, "bcp14") == "compliant"
    c["brief"]["normative"] = [dict(mapping, value="olmaz")]
    assert checker_prediction(c, "bcp14") == "unknown"
    c["normative_overrides"] = []
    assert checker_prediction(c, "bcp14") == "violation"
    assert checker_prediction(context("bcp14", "word", "söz"), "bcp14") == "unknown"


def test_term_and_forbidden_honor_scope_and_nested_approved_forms():
    c = context("term", "token", "yeni simge")
    old = dict(
        decision_id="D1",
        version=1,
        scope_keys=["token"],
        sentence_ids=["x"],
        rendering="simge",
    )
    c["decisions"] = [dict(old, kind="term", version=2, rendering="yeni simge")]
    c["forbidden"] = [old]
    assert checker_prediction(c, "term") == "compliant"
    c["rule"] = "forbidden"
    assert checker_prediction(c, "forbidden") == "compliant"
    c["output"]["sentences"][0]["text"] = "yeni simge ve simge"
    assert checker_prediction(c, "forbidden") == "violation"
    c["rule"] = "term"
    assert checker_prediction(c, "term") == "compliant"
    c["output"]["sentences"][0]["text"] = "simge"
    assert checker_prediction(c, "term") == "violation"
    c["decisions"][0]["kind"] = "unsupported"
    assert checker_prediction(c, "term") == "unknown"
    c["decisions"][0].update(kind="term", scope_keys=["unrelated"])
    assert checker_prediction(c, "term") == "unknown"
    old["sentence_ids"] = []
    c["rule"] = "forbidden"
    assert checker_prediction(c, "forbidden") == "unknown"


def test_modal_only_decisions_do_not_produce_term_compliance():
    c = context("term", "MUST", "zorunludur")
    c["source"][0]["scope_keys"] = ["MUST"]
    c["decisions"] = [
        dict(
            decision_id="D",
            version=1,
            kind="non_lexical",
            scope_keys=["MUST"],
            rendering="zorunludur",
        )
    ]
    assert checker_prediction(c, "term") == "unknown"
    with pytest.raises(ValueError):
        checker_prediction(c, "bcp14")
    c["source"] = []
    with pytest.raises(ValueError):
        checker_prediction(c, "term")


def test_lemma_predictions_require_full_original_span_not_a_match_elsewhere():
    text = "Önce simge, sonra simgeyi."
    start = text.index("simgeyi")
    assert lemma_prediction("simge", text, start, start + 7) == "yes"
    assert lemma_prediction("simge", text, start, start + 5) == "no"
    assert lemma_prediction("simge", text, 0, 4) == "no"
    with pytest.raises(ValueError):
        lemma_prediction("simge", text, 0, len(text) + 1)


def test_revision_fields_are_distinct_stable_sha256s():
    revision = prediction_revisions()
    assert revision == prediction_revisions()
    assert revision["matcher"] == "TurkishStemLemmatizer"
    assert revision["matcher_revision"] != revision["checker_revision"]
    for key in ("matcher_revision", "checker_revision"):
        assert re.fullmatch("[a-f0-9]{64}", revision[key])
