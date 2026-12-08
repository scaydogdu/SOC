# Provider-count assets for cooperation prompts

The approved B4 measurement route uses the providers' count APIs, not unpublished
local tokenizers. Official references:

- OpenAI: <https://developers.openai.com/api/reference/resources/responses/subresources/input_tokens/methods/count>
- Anthropic: <https://platform.claude.com/docs/en/api/messages/count_tokens>
- Google: <https://aistudio.google.com/api-reference/tokens/count-tokens>

`soc.cooperation.token_counts` calls only these fixed HTTPS count endpoints. It
never calls a generation endpoint. Authentication stays in headers; archives
contain model/endpoint/version, counts and input hashes, not keys or prompt text.
Actual count collection is an explicit network operation. No live measurements
were made during implementation or in the every-commit suite.

Counts use a fixed user `.` envelope with optional system text. The empty-system
baseline is measured and removed, so reported sizes are incremental system-input
counts in that fixed envelope, not a claim about billed generation tokens. Provider
estimates and actual usage can differ. Both the section and assembled system text
are measured; the existing under-2% check remains strict. The 1,024-token budget
and padding text are unchanged. Real provider validation is still required.

To record a specified JSON array of system texts into a new archive:

```sh
uv run --locked --offline python -m soc.cooperation.token_counts texts.json counts.json --family anthropic --model claude-sonnet-5-5 --record-provider-counts
```

Keys come from `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` or `GEMINI_API_KEY` /
`GOOGLE_API_KEY`. The explicit recording flag is required. Existing archives are
never overwritten; invalid replies, HTTP failures, missing keys and secret-bearing
input are rejected. Collection is sequential with no automatic retry: observe
the provider count endpoint's rate limits. It does not settle or release campaign
reservations or authorize a paid generation run.

For padding/assembled-system preparation, pass `--prepare-prompts`. The JSON job
contains `policy`, explicit `states`, `instructions`, `section_tokens` and
`maximum_receipts`. `PreparationJob.model_dump_json()` serializes the versioned
policy and `Standing` dataclasses (including dimensional evidence) correctly.
States are hypothetical/recorded measurement inputs, never new runtime evidence.
Prepare every state and system-instruction combination that the frozen run can
use, including successors/reviewers and fresh probation. A minimal job for tooling
experiments can be built with:

```python
from soc.cooperation.standing import CooperationPolicy, StandingTracker
from soc.cooperation.token_counts import PreparationJob

policy = CooperationPolicy(version="execution_review_v1")
job = PreparationJob(
    policy=policy,
    states=[StandingTracker(policy).snapshot("measurement-only")],
    instructions=["Translate."],
)
print(job.model_dump_json(indent=2))
```

This example does **not** cover a real run's state/instruction space. Preparation
measures both variants and all padding candidates using the existing renderer,
reusing already measured inputs. A receipt limit bounds the job; a changing
baseline aborts it. Full coverage and service-specific rate behavior must be
checked before freeze. Preparation uses no principal key or evaluator labels.

Put the collector's printed `identifier` and archive SHA-256 in the existing
`PromptPolicy.tokenizers` measurement-asset mapping:

```yaml
tokenizers:
  claude-sonnet-5-5:
    path: /absolute/path/to/counts.json
    sha256: PRINTED_ARCHIVE_SHA256
    identifier: provider-counts:anthropic:2023-06-01
section_tokens: 1024
```

The historical `tokenizers` field is retained for legacy configuration identity;
`provider-counts:` explicitly selects a count archive. The Anthropic API version
matches the existing generation adapter; OpenAI uses `v1`, Google `v1beta`.
Runtime performs no count HTTP calls: missing receipts fail before generation,
without local-tokenizer fallback. Changed archives, models and versions fail.
Prompt audit records include the endpoint, API version, scope and asset hash.
Approved live cooperation on real provider routes requires provider-count assets;
legacy replay and mock/reference fixtures remain available offline.

Archive hashes establish which measurements were supplied, not independent
authentication of a service response. The production measurement assets, actual
provider parity evidence and freeze remain outstanding until prepared/validated.
