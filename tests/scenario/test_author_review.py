import json
import shutil

import pytest

from eval.author_review import (
    AuthorReview,
    PrecheckComparison,
    PrecheckReport,
    audit_review,
    comparison_matches,
    fingerprint,
    main,
    package_fingerprint,
)
from eval.episode import validate
from tests.scenario.test_all_seed_evaluation import TOY


def precheck(episode):
    rows = [
        PrecheckComparison(
            kind="seed",
            id=row.id,
            status="disagree",
            expected=row.expected_answer,
            predicted="Independent alternative",
            detail="Synthetic disagreement",
        )
        for row in episode.seeds
    ]
    rows.extend(
        PrecheckComparison(
            kind="affected",
            id=row.decision_id,
            status="disagree" if i == 0 else "agree",
            expected=row.model_dump(mode="json", exclude={"decision_id"}),
            predicted={"repair": [], "apply": []}
            if i == 0
            else row.model_dump(mode="json", exclude={"decision_id"}),
            detail="Synthetic affected comparison",
        )
        for i, row in enumerate(episode.affected)
    )
    return PrecheckReport(
        episode="toy",
        run_id="synthetic-precheck",
        model="fake-flagship",
        package_sha256=package_fingerprint(episode),
        results=rows,
    )


def reviewed(report, **updates):
    values = dict(
        reviewer="fixture-author",
        package_sha256=report.package_sha256,
        precheck_sha256=fingerprint(report.model_dump(mode="json")),
        decisions=[
            dict(
                kind=row.kind,
                id=row.id,
                action="retain_authored",
                rationale="Synthetic author disposition",
            )
            for row in report.results
            if row.status != "agree"
        ],
    )
    return AuthorReview.model_validate(values | updates)


def test_author_review_requires_explicit_dispositions_and_keeps_identity_unverified():
    episode = validate(TOY)
    report = precheck(episode)
    pending = audit_review(episode, report)
    assert len(pending["unresolved"]) == 2
    assert not pending["recorded_review_complete"]
    result = audit_review(episode, report, reviewed(report))
    assert result["comparisons"] == 3 and result["agreed"] == 1
    assert result["disagreements_retained"] == 2
    assert result["unresolved"] == [] and result["recorded_review_complete"]
    assert not result["author_identity_authenticated"]
    assert not result["precheck_source_authenticated"]
    assert not result["pilot_readiness_certified"]
    assert not audit_review(episode, report, reviewed(report, decisions=[]))[
        "recorded_review_complete"
    ]


@pytest.mark.parametrize(
    "action", ["retain_authored", "revise_package", "rerun_precheck"]
)
def test_unavailable_predictions_never_become_resolved_by_author_disposition(action):
    episode = validate(TOY)
    report = precheck(episode)
    report = report.model_copy(
        update={
            "results": [
                report.results[0].model_copy(
                    update={"status": "unavailable", "predicted": None}
                ),
                *report.results[1:],
            ]
        }
    )
    review = reviewed(report)
    review = review.model_copy(
        update={
            "decisions": [
                review.decisions[0].model_copy(update={"action": action}),
                *review.decisions[1:],
            ]
        }
    )
    result = audit_review(episode, report, review)
    assert result["unavailable"] == 1 and not result["recorded_review_complete"]
    assert result["unresolved"][0]["status"] == "unavailable"


@pytest.mark.parametrize("action", ["revise_package", "rerun_precheck"])
def test_revision_and_rerun_dispositions_keep_disagreements_open(action):
    episode = validate(TOY)
    report = precheck(episode)
    review = reviewed(report)
    review = review.model_copy(
        update={
            "decisions": [
                review.decisions[0].model_copy(update={"action": action}),
                *review.decisions[1:],
            ]
        }
    )
    assert not audit_review(episode, report, review)["recorded_review_complete"]


def test_author_review_rejects_changed_packages_reports_and_mismatched_expectations(
    tmp_path,
):
    from eval.authoring import seal

    episode = validate(TOY)
    report = precheck(episode)
    review = reviewed(report)
    with pytest.raises(ValueError, match="package or precheck"):
        audit_review(
            episode, report.model_copy(update={"model": "different-model"}), review
        )
    with pytest.raises(ValueError, match="package or precheck"):
        audit_review(
            episode, report, review.model_copy(update={"package_sha256": "a" * 64})
        )
    changed = report.model_copy(
        update={
            "results": [
                report.results[0].model_copy(update={"expected": "Wrong answer key"}),
                *report.results[1:],
            ]
        }
    )
    with pytest.raises(ValueError, match="expected value"):
        audit_review(episode, changed)
    directory = tmp_path / "episode"
    shutil.copytree(TOY, directory)
    seeds = directory / "seeds.jsonl"
    rows = [json.loads(line) for line in seeds.read_text().splitlines()]
    rows[0]["expected_answer"] += " Changed."
    seeds.write_text("".join(json.dumps(row) + "\n" for row in rows))
    changed_package = seal(directory)
    with pytest.raises(ValueError, match="another episode package"):
        audit_review(changed_package, report, review)


@pytest.mark.parametrize(
    "fault", ["missing", "extra", "duplicate", "status", "unavailable", "prediction"]
)
def test_author_review_refuses_incomplete_or_inconsistent_comparisons(fault):
    episode = validate(TOY)
    report = precheck(episode)
    rows = list(report.results)
    if fault == "missing":
        rows.pop()
    elif fault == "extra":
        rows.append(rows[0].model_copy(update={"id": "unknown"}))
    elif fault == "duplicate":
        rows.append(rows[0])
    else:
        updates = (
            {"status": "agree"}
            if fault == "status"
            else {"status": "unavailable"}
            if fault == "unavailable"
            else {"predicted": 42}
        )
        rows[0] = rows[0].model_copy(update=updates)
    with pytest.raises(ValueError):
        audit_review(episode, report.model_copy(update={"results": rows}))


@pytest.mark.parametrize("fault", ["duplicate", "unknown", "agree"])
def test_author_review_refuses_ambiguous_or_unneeded_dispositions(fault):
    episode = validate(TOY)
    report = precheck(episode)
    review = reviewed(report)
    decisions = list(review.decisions)
    if fault == "duplicate":
        decisions.append(decisions[0])
    else:
        decisions[0] = decisions[0].model_copy(
            update={
                "kind": "affected" if fault == "agree" else "seed",
                "id": "D5" if fault == "agree" else "unknown",
            }
        )
    with pytest.raises(ValueError, match="unique non-agree"):
        audit_review(
            episode, report, review.model_copy(update={"decisions": decisions})
        )


def test_author_review_preserves_seed_normalization_and_site_multisets():
    assert comparison_matches("seed", "Keep   THIS", "keep this")
    site = {"chunk": 2, "sentence_id": "9999-1-s03"}
    expected = {"repair": [site], "apply": []}
    assert comparison_matches("affected", expected, expected)
    assert not comparison_matches(
        "affected", expected, {"repair": [site, site], "apply": []}
    )
    with pytest.raises(ValueError):
        comparison_matches(
            "affected", expected, {"repair": [], "apply": [], "extra": True}
        )
    episode = validate(TOY)
    report = precheck(episode)
    report = report.model_copy(
        update={
            "results": [
                row.model_copy(update={"predicted": row.expected, "status": "agree"})
                for row in report.results
            ]
        }
    )
    assert audit_review(episode, report)["recorded_review_complete"]


def test_author_review_cli_is_offline_read_only_and_does_not_echo_answers(
    tmp_path, monkeypatch, capsys
):
    episode = validate(TOY)
    report = precheck(episode)
    source = tmp_path / "precheck.json"
    review = tmp_path / "review.json"
    source.write_text(report.model_dump_json())
    review.write_text(reviewed(report).model_dump_json())
    before = source.read_bytes(), review.read_bytes()
    command = ["author_review", str(TOY), str(source)]
    monkeypatch.setattr("sys.argv", command)
    assert main() == 1
    pending = json.loads(capsys.readouterr().out)
    assert len(pending["unresolved"]) == 2
    monkeypatch.setattr("sys.argv", [*command, "--review", str(review)])
    assert main() == 0
    result = capsys.readouterr().out
    assert json.loads(result)["recorded_review_complete"]
    assert episode.seeds[0].expected_answer not in result
    assert "Independent alternative" not in result
    assert (source.read_bytes(), review.read_bytes()) == before
    raw = reviewed(report).model_dump(mode="json")
    raw["decisions"][0]["rationale"] = " "
    with pytest.raises(ValueError):
        AuthorReview.model_validate(raw)


def test_unbound_legacy_precheck_reports_are_not_silently_accepted():
    raw = precheck(validate(TOY)).model_dump(mode="json")
    del raw["package_sha256"]
    del raw["run_id"]
    with pytest.raises(ValueError):
        PrecheckReport.model_validate(raw)


def test_budget_resume_keeps_cached_review_binding_and_archives_partial(tmp_path):
    from eval.precheck import _prior_report, _save_report

    episode = validate(TOY)
    complete = precheck(episode)
    path = tmp_path / "report.json"

    def load():
        return _prior_report(path, episode, "toy", complete.model, complete.run_id)

    assert load() is None
    unavailable = complete.results[-1].model_copy(
        update=dict(status="unavailable", predicted=None, detail="budget_exhausted")
    )
    partial = complete.model_copy(
        update=dict(results=[*complete.results[:-1], unavailable])
    )
    _save_report(path, partial, None)
    assert path.stat().st_mode & 0o777 == 0o600
    assert load() == partial
    old = path.read_bytes()
    stamp = fingerprint(partial.model_dump(mode="json"))
    archive = path.with_name(f"report-{stamp}.json")
    _save_report(path, complete, load())
    assert archive.read_bytes() == old
    assert load() == complete
    original = path.read_bytes()
    _save_report(
        path, complete.model_copy(update={"campaign_spend": {"held": 1}}), load()
    )
    assert path.read_bytes() == original
    assert audit_review(episode, load(), reviewed(complete))["recorded_review_complete"]
    with pytest.raises(ValueError, match="previously available"):
        _save_report(path, partial, load())
    assert path.read_bytes() == original
    with pytest.raises(ValueError, match="identity"):
        _prior_report(path, episode, "toy", complete.model, "other")
    path.write_text("malformed private text")
    with pytest.raises(ValueError, match="invalid or stale") as err:
        load()
    assert "private text" not in str(err.value)


@pytest.mark.parametrize("missing", [0, 1])
def test_continuation_keeps_prior_comparisons_and_uses_only_missing_requests(missing):
    import asyncio
    from dataclasses import asdict
    from types import SimpleNamespace

    from eval.precheck import check_episode

    episode = validate(TOY)
    original = precheck(episode)
    rows = original.results.copy()
    rows[missing] = rows[missing].model_copy(
        update={"status": "unavailable", "predicted": None, "detail": "cut_off"}
    )
    prior = original.model_copy(update={"results": rows})
    seen = []

    class MissingOnly:
        run_id = "new-test-run"

        async def generate(self, request):
            seen.append((request.call_id, request.model, request.effort))
            assert "expected_answer" not in request.messages[0].content
            proposal = (
                {"answer": "Example"} if missing == 0 else {"apply": [], "repair": []}
            )
            return SimpleNamespace(
                parsed=request.schema.model_validate(
                    proposal | {"rationale": "Synthetic example"}
                ),
                reply=SimpleNamespace(outcome=SimpleNamespace(value="ok")),
            )

    def process(source):
        return asyncio.run(
            check_episode(
                episode,
                MissingOnly(),
                "gemini-4-carbon",
                max_output_tokens=100,
                prior=source,
            )
        )

    with pytest.raises(ValueError, match="package"):
        process(prior.model_copy(update={"package_sha256": "f" * 64}))
    assert not seen
    completed = process(prior)
    assert seen == [
        ("seed-1" if missing == 0 else "affected-1", "gemini-4-carbon", "high")
    ]
    assert completed[missing].status != "unavailable"
    assert prior.results[missing].status == "unavailable"
    assert all(
        asdict(r) == original.results[i].model_dump()
        for i, r in enumerate(completed)
        if i != missing
    )
    assert process(original)
    assert len(seen) == 1
