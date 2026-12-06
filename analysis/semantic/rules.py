"""Small Python lifecycle pairs over original public event/model records."""

from analysis.semantic.data import executor_models
from soc.ledger.models import VersionChange
from soc.ledger.schema.validation import version_iri


def versions(archive):
    return [
        (e, VersionChange.model_validate(e.payload["data"]))
        for e in archive.events
        if e.new_version is not None
    ]


def authority(archive):
    issues = []
    for e, c in versions(archive):
        v = c.version
        i = c.commitment
        if i.authority == "triad":
            allowed = c.approval is not None and e.actor.agent in c.approval.triad
        elif i.authority == "principal":
            allowed = e.actor.agent == i.owner == v.ratifier
        else:
            allowed = v.version == 1 or e.actor.agent == i.owner
        # Mirrors analysis rule, and reports a legacy mismatch instead of fixing runtime.
        if not allowed or e.actor.agent != v.ratifier:
            issues.append(v.commitment_id + ":" + str(v.version))
    return issues


def intervals(archive):
    issues = []
    previous = {}
    for e, c in versions(archive):
        v = c.version
        if v.valid_from != e.seq or (
            c.commitment.id in previous and v.valid_from <= previous[c.commitment.id]
        ):
            issues.append(c.commitment.id + ":" + str(v.version))
        previous[c.commitment.id] = v.valid_from
    return issues


def chain(archive):
    issues = []
    previous = {}
    for e, c in versions(archive):
        v = c.version
        old = previous.get(c.commitment.id, 0)
        nodes = e.payload["@graph"]
        record = next(
            node
            for node in nodes
            if node.get("@id") == version_iri(c.commitment.id, v.version)
        )
        if (
            v.version != old + 1
            or e.base_version != old
            or (
                old and record.get("wasRevisionOf") != version_iri(c.commitment.id, old)
            )
        ):
            issues.append(c.commitment.id + ":" + str(v.version))
        previous[c.commitment.id] = v.version
    return issues


def epochs(archive):
    previous = None
    issues = []
    for e in archive.events:
        if (models := executor_models(e)) is not None:
            if previous is not None and previous != models[0]:
                issues.append(str(e.seq))
            previous = models[1]
    return issues


def ballots(archive):
    issues = []
    for _, c in versions(archive):
        if c.commitment.authority != "triad":
            continue
        approval = c.approval
        actual = [
            event.payload["data"]
            for event in archive.events
            if event.type == "VoteCast"
            and event.payload["data"]["decision_id"]
            == version_iri(c.commitment.id, c.version.version)
        ]
        if (
            approval is None
            or {b["voter"] for b in actual} != set(approval.triad)
            or {b["voter"] for b in actual if b["choice"] == c.version.rendering}
            != set(approval.approvers)
        ):
            issues.append(c.commitment.id + ":" + str(c.version.version))
    return issues


def evidence(archive):
    source = {s.id: s.text for s in archive.episode.source}
    issues = []
    for _, c in versions(archive):
        v = c.version
        q = v.source_quote
        if v.state in {"ratified", "amended"} and (
            q is None
            or q.sentence_id not in source
            or q.text not in source[q.sentence_id]
        ):
            issues.append(c.commitment.id + ":" + str(v.version))
    return issues


PAIRS = {
    "Authority": authority,
    "Intervals": intervals,
    "Chain": chain,
    "Epochs": epochs,
    "Ballots": ballots,
    "Evidence": evidence,
}
