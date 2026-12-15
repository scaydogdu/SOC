"""Run the stock RAG repair selector on the shared synthetic snapshots."""

from soc.baseline.memory import RAGMemory
from soc.baseline.retrieval import HashEmbedder
from soc.enforce.checker import Checker
from soc.episode import Approval, Brief, Clause, Revision, Sentence
from soc.memory import ChunkInput, ChunkOutput, PromptContext, Translation


def rag_targets(case: dict) -> set[str]:
    """Return sentence IDs selected by the existing retrospective RAG policy.

    Each scored sentence has its own chunk to make sentence-level selection
    observable. The fixture's body and concept labels limit the search equally
    for all arms. Note retrieval does not participate in affected_chunks.
    """
    concept = case["concept"]
    old_form = case["forms_before"]["full"]
    new_form = case["forms_after"]["full"]
    brief = Brief(clauses=[Clause(id="B1", text=case["event"])])
    memory = RAGMemory(HashEmbedder(), Checker())
    approval = Approval(
        decision_id="D1",
        value=old_form,
        scope_keys=[concept],
        kind="term",
        chunk=1,
        brief_clause_ids=["B1"],
    )
    approved = memory.record_approval(approval, brief)
    original_context = PromptContext("", (approved.ref,))
    eligible = {}
    for position, row in enumerate(case["after"], 1):
        if row["role"] != "body" or not row["mentions"]:
            continue
        sentence_id = row["id"]
        source = Sentence(
            id=sentence_id,
            section="1",
            text=row["source"],
            reading_text=row["source"],
            scope_keys=[concept],
        )
        memory.after_output(
            ChunkInput(position, (source,)),
            ChunkOutput(
                sentences=[
                    Translation(sentence_id=sentence_id, text=row["translation"])
                ]
            ),
            original_context,
        )
        eligible[position] = sentence_id

    # Revision keeps the approved wording when only order or roles changed.
    revision = Revision(decision_id=approval.decision_id, value=new_form)
    change = memory.apply_revision(revision, brief)
    return {eligible[position] for position in memory.affected_chunks(change)}
