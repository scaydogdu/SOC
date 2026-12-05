"""Offline RDF export, competency queries, shadow-gate reports and corpus audits."""

import argparse
import json
from pathlib import Path

from rdflib import Dataset

from analysis.semantic.data import export, load, serialize, unchanged
from analysis.semantic.fixtures import generate
from analysis.semantic.questions import IDS, sparql_answers, view
from analysis.semantic.report import corpus, ontology_html, render


def write(path, content, archives=()):
    protected = {Path(p).resolve() for a in archives for p in a.hashes}
    if path.resolve() in protected or path.name in {
        "ledger.sqlite",
        "cooperation.sqlite",
    }:
        raise ValueError("output would overwrite a recorded input")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("export", "report"):
        p = commands.add_parser(name)
        p.add_argument("run", type=Path)
        p.add_argument("episode", type=Path)
        p.add_argument("--out", type=Path, required=True)
        if name == "report":
            p.add_argument("--repeats", type=int, default=3)
    p = commands.add_parser("corpus")
    p.add_argument("runs", type=Path, nargs="*")
    p.add_argument("--manifest", type=Path)
    p.add_argument("--episode", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--repeats", type=int, default=3)
    p = commands.add_parser("query")
    p.add_argument("dataset", type=Path)
    p.add_argument("question")
    p.add_argument(
        "--raw",
        action="store_true",
        help="Query all recorded graphs with a custom .rq file instead of the reconciled competency view",
    )
    p = commands.add_parser("fixtures")
    p.add_argument("--out", type=Path, required=True)
    p = commands.add_parser("ontology")
    p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "fixtures":
        print(json.dumps(generate(args.out), indent=2))
        return
    if args.command == "ontology":
        write(args.out, ontology_html())
        return
    if args.command == "query":
        with unchanged([args.dataset]):
            ds = Dataset(default_union=True).parse(args.dataset, format="trig")
            if args.question in IDS:
                if args.raw:
                    parser.error(
                        "--raw requires a custom .rq file; named competency questions use the reconciled view"
                    )
                result = sparql_answers(ds, args.question)
            else:
                query_path = Path(args.question)
                query = query_path.read_text()
                forbid_network(query)
                query_result = (ds if args.raw else view(ds)).query(query)
                columns = tuple(str(variable) for variable in query_result.vars)
                result = [
                    {
                        column: "" if row[column] is None else str(row[column])
                        for column in columns
                    }
                    for row in query_result
                ]
                result.sort(key=lambda row: tuple(row[column] for column in columns))
            print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
            return
    if args.command in {"export", "report"}:
        archives = [load(args.run, args.episode)]
    else:
        sources = json.loads(args.manifest.read_text()) if args.manifest else []
        for run in args.runs:
            metadata = run / "semantic_source.json"
            episode = args.episode or (
                Path(json.loads(metadata.read_text())["episode"])
                if metadata.exists()
                else None
            )
            if episode is None:
                parser.error("supply --episode or a per-run semantic_source.json")
            sources.append({"run": str(run), "episode": str(episode)})
        if not sources:
            parser.error("corpus needs runs or --manifest")
        identities = [Path(s["run"]).resolve() for s in sources]
        if len(set(identities)) != len(identities):
            raise ValueError("duplicate corpus run directory")
        archives = [load(Path(s["run"]), Path(s["episode"])) for s in sources]
    with unchanged([p for a in archives for p in a.hashes]):
        if args.command == "export":
            write(args.out, serialize(export(archives[0])), archives)
        else:
            result = corpus(archives, repeats=args.repeats)
            write(args.out, render(result), archives)
            write(
                args.out.with_suffix(".json"),
                json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                archives,
            )
            if not result["all_agree"]:
                raise SystemExit(
                    "Audit findings retained in report; mismatch requires review"
                )


def forbid_network(query):
    from pyparsing import ParseResults
    from rdflib.plugins.sparql.parser import parseQuery
    from rdflib.plugins.sparql.parserutils import CompValue

    def walk(node):
        if isinstance(node, CompValue):
            if node.name in {"ServiceGraphPattern", "DatasetClause"}:
                raise ValueError("offline queries cannot use SERVICE or FROM")
            for value in node.values():
                walk(value)
        elif isinstance(node, (list, tuple, ParseResults)):
            for value in node:
                walk(value)

    walk(parseQuery(query))


if __name__ == "__main__":
    main()
