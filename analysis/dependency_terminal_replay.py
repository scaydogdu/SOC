"""Replay the dependency selectors on the frozen terminal Pilot 02 translations."""

import argparse
import hashlib
import json
from pathlib import Path

from analysis.dependency_graph import graph_requirements
from analysis.dependency_planner_probe import (
    dependency_targets,
    procedural_requirements,
)
from analysis.dependency_rag import rag_targets
from eval.author_review import package_fingerprint
from eval.episode import validate
from soc.enforce.checker import Checker
from soc.episode import load_runtime

EPISODE = Path("data/drafts/pilot-02-rfc9449")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(directory, filename):
    return json.loads((directory / filename).read_text())


def verify_bundle(directory):
    manifest = directory / "SHA256SUMS"
    listed = {}
    for row in manifest.read_text().splitlines():
        expected, relative = row.split(maxsplit=1)
        path = (directory / relative).resolve()
        if not path.is_relative_to(directory) or path in listed:
            raise ValueError("Invalid campaign manifest path")
        if digest(path) != expected:
            raise ValueError(f"Campaign checksum mismatch: {relative}")
        listed[path] = expected
    return listed


def literal_case(decision, old, new, source, starting):
    """Adapt approved scope and observed draft text to the probe's literal mode."""
    case = {
        "id": decision,
        "mode": "literal",
        "event": "The terminal pilot changed the approved rendering.",
        "concept": decision,
        "forms_before": dict.fromkeys(("full", "short"), old["term"]),
        "forms_after": dict.fromkeys(("full", "short"), new["term"]),
    }
    for phase, rule in (("before", old), ("after", new)):
        sites = set(rule["sites"])
        case[phase] = [
            {
                "id": sid,
                "source": row.reading_text,
                "translation": starting[sid],
                "role": "body",
                "mentions": sid in sites,
            }
            for sid, row in source.items()
        ]
    return case


def complies(text, old, new, checker):
    if old in new:
        # A full citation contains the retired bare tag. Count any extra bare use.
        return new in text and old not in text.replace(new, "")
    return bool(checker.find_rendering(new, text)) and not checker.find_rendering(
        old, text
    )


def selections(starting, source, rules):
    checker = Checker()
    stock, python, rdf = set(), set(), set()
    exact_requirements = 0
    for decision, old, new in rules:
        case = literal_case(decision, old, new, source, starting)
        before_python = procedural_requirements(case, "before")
        after_python = procedural_requirements(case, "after")
        before_rdf = graph_requirements(case, "before")
        after_rdf = graph_requirements(case, "after")
        exact_requirements += before_python == before_rdf and after_python == after_rdf
        # The live text can use inflection or repeat a rendering within one site.
        # Mark a compliant site with its new form so both planners share the same check.
        current = {
            sid: new["term"]
            if complies(starting[sid], old["term"], new["term"], checker)
            else None
            for sid in source
        }
        stock.update((decision, sid) for sid in rag_targets(case))
        python.update(
            (decision, sid)
            for sid in dependency_targets(before_python, after_python, current)
        )
        rdf.update(
            (decision, sid)
            for sid in dependency_targets(before_rdf, after_rdf, current)
        )
    return {
        "stock_rag": stock,
        "rag_plus_procedural": stock | python,
        "rag_plus_graph": stock | rdf,
    }, exact_requirements


def target_counts(selected, gold):
    return {
        "selected": len(selected),
        "true_positives": len(selected & gold),
        "false_positives": len(selected - gold),
        "false_negatives": len(gold - selected),
        "exact_target_set": selected == gold,
    }


def recorded_prompt_targets(campaign, prefix, earlier):
    stage = read(campaign, f"prompts/{prefix}3.json")
    return set().union(
        *(set(block["source"]) & earlier.keys() for block in stage["chunks"])
    )


def replay_finished(arms, gold_repair, gold_apply, rules):
    checker = Checker()
    forms = {decision: (old["term"], new["term"]) for decision, old, new in rules}

    def passed(document, pairs):
        return sum(
            complies(document[sid], *forms[decision], checker)
            for decision, sid in pairs
        )

    results = {}
    for arm, observation in arms.items():
        first, final, recorded, evaluated = observation
        variants = {}
        for selector, selected in evaluated.items():
            target_ids = {sid for _, sid in selected}
            replayable = target_ids <= recorded
            repaired = (
                first | {sid: final[sid] for sid in target_ids} if replayable else None
            )
            variants[selector] = target_counts(selected, gold_repair) | {
                "available_archived_repairs": len(target_ids & recorded),
                "all_candidates_available": replayable,
                "repair_checks_before": passed(first, gold_repair),
                "repair_checks_after": passed(repaired, gold_repair)
                if replayable
                else None,
                "forward_checks_after": passed(repaired, gold_apply)
                if replayable
                else None,
                "exact_recorded_repair_targets": target_ids == recorded,
                "exact_recorded_final_document": repaired == final
                if replayable
                else None,
            }
        results[arm] = variants
    return results


def run(campaign):
    manifest = verify_bundle(campaign)
    context = read(campaign, "evidence/context.json")
    lock = read(campaign, "lock.json")
    runtime = load_runtime(EPISODE)
    source = {row.id: row for row in runtime.source}
    prior = {
        sid: source[sid]
        for chunk in runtime.events.chunks[: runtime.events.brief_change.chunk]
        for sid in chunk.sentence_ids
        if source[sid].translatable
    }
    initial = context["initial"]["commitments"]
    revised = context["revised"]["commitments"]
    rules = [
        (decision, old, revised[decision])
        for decision, old in initial.items()
        if revised[decision]["version"] != old["version"]
    ]
    if not rules or any(
        set(old["sites"]) != set(new["sites"]) for _, old, new in rules
    ):
        raise ValueError(
            "This terminal replay expects stable scopes and literal revisions"
        )

    arms = {}
    draft_variants = {}
    exact = 0
    for prefix, arm in zip("AB", lock["arm_order"], strict=True):
        first = read(campaign, f"arms/{arm}/first.json")
        final = read(campaign, f"arms/{arm}/final.json")
        if first.keys() != source.keys() or final.keys() != source.keys():
            raise ValueError("Observed text coverage changed")
        recorded = recorded_prompt_targets(campaign, prefix, prior)
        evaluated, matches = selections(first, prior, rules)
        arms[arm] = (first, final, recorded, evaluated)
        exact += matches
        for role in ("executor", "peer"):
            drafts = {
                sid: text
                for batch in (1, 2)
                for sid, text in read(
                    campaign, f"outputs/{prefix}{batch}-{role}.json"
                ).items()
                if sid in prior
            }
            if drafts.keys() != prior.keys():
                raise ValueError("Incomplete draft coverage")
            draft_variants[f"{arm}_{role}"], _ = selections(drafts, prior, rules)

    # Assessment data are loaded only after every selector has returned.
    sealed = validate(EPISODE)
    if package_fingerprint(sealed) != context["seal"]:
        raise ValueError("Episode seal differs from campaign")
    gold_repair = {
        (item.decision_id, site.sentence_id)
        for item in sealed.affected
        for site in item.repair
    }
    gold_apply = {
        (item.decision_id, site.sentence_id)
        for item in sealed.affected
        for site in item.apply
    }
    if not all(
        path.is_file() and digest(path) == expected
        for path, expected in manifest.items()
    ):
        raise ValueError("Campaign evidence changed during replay")
    return {
        "experiment": "Repair-selector replay on the multi-model terminal Pilot 02 pair",
        "episode": EPISODE.name,
        "campaign_files_verified": len(manifest),
        "manifest_sha256": digest(campaign / "SHA256SUMS"),
        "episode_seal": context["seal"],
        "method": {
            "observations": "One matched terminal-model pair on Pilot 02. Each selector was replayed against each retained earlier translation of the same source.",
            "selection": "Reused the stock RAG selector and the procedural and RDF dependency planners. Shared applicability comes from authorized before/after commitment scopes. The planners use the same terminal lexical rule for eligibility to repair, including repeated or inflected occurrences and embedded citation tags. Sites were scored against separately sealed labels after selection.",
            "worker": "For a selected archived repair, all selectors receive the same saved, accepted replacement from that starting arm. Unselected lines and later translations are carried through. Empty or unavailable counterfactual candidates are reported without regenerating.",
            "draft_sensitivity": "The alternative executor and peer drafts are related intermediate versions from the same pair. Compare selection only, without extrapolating accepted repair text or treating these as new trials.",
            "scope": "This run revised two literal renderings at stable scopes. No first-use, ordering, or role change was present. Results are descriptive and based on recorded text, with zero additional model calls.",
        },
        "observed_source_arms": len(arms),
        "literal_revision_rules": len(rules),
        "earlier_translatable_rows_per_arm": len(prior),
        "retrospective_gold_sites_per_arm": len(gold_repair),
        "forward_gold_sites_per_arm": len(gold_apply),
        "graph_procedural_requirements_agreed": exact,
        "graph_procedural_requirement_comparisons": len(arms) * len(rules),
        "observed_text_replays": replay_finished(arms, gold_repair, gold_apply, rules),
        "draft_sensitivity": {
            draft: {
                label: target_counts(targets, gold_repair)
                for label, targets in selected.items()
            }
            for draft, selected in draft_variants.items()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path)
    parser.add_argument("--write", type=Path, help="Save aggregate JSON")
    args = parser.parse_args()
    result = run(args.campaign.resolve())
    payload = json.dumps(result, indent=2) + "\n"
    if args.write:
        with args.write.open("x", encoding="utf-8") as output:
            output.write(payload)
    print(payload, end="")


if __name__ == "__main__":
    main()
