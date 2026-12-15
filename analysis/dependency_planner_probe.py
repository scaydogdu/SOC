"""Compare three repair selectors on synthetic document changes.

Run from the repository root with:
    python -m analysis.dependency_planner_probe
"""

import argparse
import hashlib
import json
import re
from pathlib import Path

from analysis.dependency_graph import graph_requirements
from analysis.dependency_rag import rag_targets

FIXTURE = Path(__file__).with_name("fixtures") / "dependency_planner_cases.json"


def applicable(row):
    return row["role"] == "body" and row["mentions"]


def procedural_requirements(case, phase):
    """Resolve the same rule by scanning the ordered sentence records."""
    forms = case[f"forms_{phase}"]
    requirements = {}
    for row in case[phase]:
        if applicable(row):
            form = "short" if case["mode"] == "first_use" and requirements else "full"
            requirements[row["id"]] = forms[form]
    return requirements


def surfaces(case):
    forms = {
        form
        for phase in ("before", "after")
        for form in case[f"forms_{phase}"].values()
    }
    return re.compile(
        "|".join(
            re.escape(form)
            for form in sorted(forms, key=lambda item: (-len(item), item))
        )
    )


def surface_span(pattern, row):
    matches = list(pattern.finditer(row["translation"]))
    if len(matches) != 1:
        raise ValueError(f"{row['id']} must have exactly one recognized rendering")
    return matches[0]


def dependency_targets(before, after, starting_forms):
    """Only reevaluate sites whose applicable output requirement has changed."""
    return {
        site
        for site, form in after.items()
        if before.get(site) != form and starting_forms[site] != form
    }


def scripted_repair(row, pattern, required):
    """Apply a single authorized phrase substitution inside a selected sentence."""
    if not applicable(row):
        return row["translation"]
    span = surface_span(pattern, row)
    return (
        row["translation"][: span.start()] + required + row["translation"][span.end() :]
    )


def score(selected, gold_ids, expected, final, policy_ids, protected_ids):
    return {
        "selected": sorted(selected),
        "true_positives": len(selected & gold_ids),
        "false_positives": len(selected - gold_ids),
        "false_negatives": len(gold_ids - selected),
        "exact_target_set": selected == gold_ids,
        "correct_policy_sites": sum(
            final[site] == expected[site] for site in policy_ids
        ),
        "protected_sites_altered": sum(
            final[site] != expected[site] for site in protected_ids
        ),
        "exact_final_document": final == expected,
        "repair_candidates_applied": len(selected & policy_ids),
    }


def run_case(case, worker_candidates):
    """Run planners on the observable case, then score against held-out gold."""
    observable = {key: value for key, value in case.items() if key != "gold"}
    pattern = surfaces(observable)
    initial = {row["id"]: row for row in observable["after"]}
    before_procedural = procedural_requirements(observable, "before")
    after_procedural = procedural_requirements(observable, "after")
    before_graph = graph_requirements(observable, "before")
    after_graph = graph_requirements(observable, "after")
    policy_ids = set(after_procedural)
    protected_ids = {site for site, row in initial.items() if row["role"] != "body"}
    starting_forms = {
        site: surface_span(pattern, row).group()
        for site, row in initial.items()
        if applicable(row)
    }
    stock_targets = rag_targets(observable)
    selectors = {
        "current_rag": stock_targets,
        "rag_plus_procedural": stock_targets
        | dependency_targets(before_procedural, after_procedural, starting_forms),
        "rag_plus_graph": stock_targets
        | dependency_targets(before_graph, after_graph, starting_forms),
    }

    initial_text = {site: row["translation"] for site, row in initial.items()}
    # The same scripted renderer and after-state prompt requirements are available
    # after selection. The planner comparison therefore depends on selection alone.
    repaired = {
        site: scripted_repair(row, pattern, after_procedural[site])
        for site, row in initial.items()
        if site in policy_ids
    }
    gold_ids = set(case["gold"]["repair_ids"])
    gold_translations = case["gold"]["final_translations"]
    if set(gold_translations) != gold_ids or not gold_ids <= policy_ids:
        raise ValueError(f"{case['id']} has inconsistent or out-of-scope gold")
    expected = initial_text | gold_translations
    if any(initial_text[site] == expected[site] for site in gold_ids):
        raise ValueError(f"{case['id']} gold contains an unchanged sentence")

    if worker_candidates is not None and (
        set(worker_candidates) != policy_ids
        or any(
            not isinstance(candidate, str) or not candidate.strip()
            for candidate in worker_candidates.values()
        )
    ):
        raise ValueError(f"{case['id']} has incomplete worker candidate coverage")

    renderers = {"scripted": repaired}
    whole_review = None
    if worker_candidates is not None:
        renderers["shared_model"] = worker_candidates
        full_review_document = initial_text | worker_candidates
        whole_review = {
            "sites_reviewed": len(worker_candidates),
            "altered_sites": sum(
                full_review_document[site] != initial_text[site]
                for site in worker_candidates
            ),
            "exact_final_document": full_review_document == expected,
        }
    scores = {renderer: {} for renderer in renderers}
    for arm, selected in selectors.items():
        if not selected <= initial.keys():
            raise ValueError(f"{arm} returned an unknown sentence")
        for renderer, candidates in renderers.items():
            final = initial_text | {
                site: candidates.get(site, initial_text[site]) for site in selected
            }
            scores[renderer][arm] = score(
                selected, gold_ids, expected, final, policy_ids, protected_ids
            )
    return {
        "case": case["id"],
        "event": case["event"],
        "mode": case["mode"],
        "max_candidate_applications_per_arm": len(policy_ids),
        "gold_targets": sorted(gold_ids),
        "policy_sites": len(policy_ids),
        "protected_sites": len(protected_ids),
        "graph_procedural_requirements_agree": (
            before_procedural == before_graph and after_procedural == after_graph
        ),
        "renderers": scores,
        "whole_document_review_sensitivity": whole_review,
    }


def aggregate(rows, renderer, arm):
    results = [row["renderers"][renderer][arm] for row in rows]
    totals = {
        field: sum(result[field] for result in results)
        for field in (
            "true_positives",
            "false_positives",
            "false_negatives",
            "exact_target_set",
            "correct_policy_sites",
            "protected_sites_altered",
            "exact_final_document",
            "repair_candidates_applied",
        )
    }
    tp = totals["true_positives"]
    proposed = tp + totals["false_positives"]
    expected = tp + totals["false_negatives"]
    return totals | {
        "target_precision": tp / proposed if proposed else None,
        "target_recall": tp / expected if expected else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path, help="Write aggregate and per-case JSON")
    parser.add_argument(
        "--worker", type=Path, help="Replay a common blinded model worker's candidates"
    )
    args = parser.parse_args()
    fixture = FIXTURE.read_bytes()
    cases = json.loads(fixture)["cases"]
    worker_bytes = args.worker.read_bytes() if args.worker else None
    candidates = json.loads(worker_bytes) if worker_bytes is not None else None
    if candidates is not None and set(candidates) != {case["id"] for case in cases}:
        raise ValueError("Worker candidates must cover exactly the fixture cases")
    rows = [
        run_case(case, None if candidates is None else candidates[case["id"]])
        for case in cases
    ]
    if not rows:
        raise ValueError("experiment has no cases")
    totals = {
        renderer: {arm: aggregate(rows, renderer, arm) for arm in arms}
        for renderer, arms in rows[0]["renderers"].items()
    }
    report = {
        "experiment": "Synthetic three-arm repair dependency comparison",
        "fixture_sha256": hashlib.sha256(fixture).hexdigest(),
        "worker_candidates_sha256": hashlib.sha256(worker_bytes).hexdigest()
        if worker_bytes is not None
        else None,
        "method": {
            "intervention": "Add a planner that compares before/after requirements for first eligible body mention, driven by explicit role, mention, and order facts.",
            "baseline": "The stock RAGMemory affected_chunks selector over cached translations, with its existing checker and editable sentence scope. No LLM re-reading or note retrieval is invoked by this selector.",
            "procedural": "Scan the ordered public sentence records in Python. Both enhanced arms add their dependency targets to the stock RAG targets.",
            "graph": "Materialize the same public document and policy facts as RDF and compute the requirements with SPARQL.",
            "repair": "The scripted control applies exact phrase replacement with the required form. When supplied, the shared model replay applies one blinded in-session worker's candidate translations for all eligible sentences, filtered separately by each arm's targets. The worker saw equivalent public inputs for every sentence and had no access to any selector output or gold. Candidates are reused across arms. The replay makes no network calls.",
            "scoring": "Separately authored target labels and expected final text were excluded from all selectors. We scored exact target sets, target precision and recall, and exact agreement with held-out expected document text under a shared renderer.",
            "limits": "Constructed cases with supplied mention and role metadata. This assesses repair-target selection and resulting lexical policy conformity under shared renderers. It leaves open-ended revision quality and live token costs unmeasured. The whole-document sensitivity applies all blinded model candidates to the eligible sites without invoking the RAG selector.",
        },
        "cases": len(rows),
        "gold_repairs": sum(len(row["gold_targets"]) for row in rows),
        "policy_sites": sum(row["policy_sites"] for row in rows),
        "protected_sites": sum(row["protected_sites"] for row in rows),
        "graph_procedural_requirement_agreement": sum(
            row["graph_procedural_requirements_agree"] for row in rows
        ),
        "renderers": totals,
        "whole_document_review_sensitivity": {
            field: sum(row["whole_document_review_sensitivity"][field] for row in rows)
            for field in ("sites_reviewed", "altered_sites", "exact_final_document")
        }
        if candidates is not None
        else None,
        "per_case": rows,
    }
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.write:
        with args.write.open("x", encoding="utf-8") as stream:
            stream.write(payload)
    print(payload, end="")


if __name__ == "__main__":
    main()
