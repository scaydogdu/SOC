"""One translation executor at a time for a descriptive reference cell.

The planner supplies the package and model tiers. The caller must choose an
effort and supply a fresh memory with an explicit digest of its handover and
retrieval settings. No reference policy, campaign or provider is selected here.
"""

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from soc.enforce.checker import Checker
from soc.episode import NonBlank, Record
from soc.interventions import DraftIntervention
from soc.memory import Memory
from soc.orchestrator.freeze import Registration, require_registration
from soc.orchestrator.prompts import digest
from soc.orchestrator.runner import ExperimentSettings, RunResult, RunSpec, run_episode
from soc.providers.client import ModelClient
from soc.providers.models import Mode

type _Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
type _Tiers = Mapping[str, Mapping[str, str]]
type _Packages = Mapping[str, Mapping[str, object]]


def _public_digest(directory: Path) -> str:
    # Match the planner's sorted manifest fingerprint without opening a
    # manifest, principal key, or any other private episode material.
    hashes = {}
    for name in ("brief.yaml", "events.yaml", "source.jsonl"):
        path = directory / name
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"expected a regular public episode file: {name}")
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest(json.dumps(hashes, sort_keys=True))


class ReferenceSlot(Record):
    """An unassigned reference row from scripts.study_matrix."""

    episode: NonBlank
    package_sha256: _Digest
    replicate: int = Field(ge=0, le=0)
    arm: Literal["reference"]
    condition: Literal["anthropic-flagship", "google-flagship", "openai-flagship"]
    model: NonBlank
    effort: None
    block: None

    def preflight(
        self, episode_dir: Path, *, packages: _Packages, model_tiers: _Tiers
    ) -> str:
        """Check public bytes and resolve A7's successor without a model client."""
        package = packages.get(self.episode)
        if package is None or package.get("package_sha256") != self.package_sha256:
            raise ValueError("reference slot does not match the planned package")
        if _public_digest(episode_dir) != package.get("public_sha256"):
            raise ValueError("public episode differs from the planned package")
        tiers = model_tiers.get(self.condition.removesuffix("-flagship"))
        if tiers is None or tiers.get("flagship") != self.model:
            raise ValueError("reference requires the family's planned flagship")
        successor = tiers.get("successor")
        if not successor or successor in (self.model, tiers.get("member")):
            raise ValueError("reference requires the planned small successor")
        if any(
            {self.model, successor}.intersection(other.values())
            for family, other in model_tiers.items()
            if self.condition != f"{family}-flagship"
        ):
            raise ValueError("reference and successor cannot belong to another family")
        return successor


class ReferenceSpec(Record):
    slot: ReferenceSlot
    run_id: NonBlank
    code_commit: NonBlank
    effort: Literal["low", "high"]
    memory_policy_sha256: _Digest


class _BoundRun(RunSpec):
    # run_episode includes these in the resume journal and the run manifest.
    package_sha256: _Digest
    memory_implementation: str
    memory_policy_sha256: _Digest


async def run_reference_episode(
    episode_dir: Path,
    run_dir: Path,
    *,
    spec: ReferenceSpec,
    packages: _Packages,
    model_tiers: _Tiers,
    experiment: ExperimentSettings,
    memory: Memory,
    checker: Checker,
    client: ModelClient,
    draft_intervention: DraftIntervention | None,
    registration: Registration | None = None,
) -> RunResult:
    """Run or resume the shared single-executor protocol with no triad workers.

    Pass the verified planner mappings and a fresh, episode-aware memory.
    The memory's executor_change supplies the handover. A configured meaning
    resolver remains a separate checker call. This function does not perform
    campaign authorization, verify private inputs or create live routes.
    """
    slot = spec.slot
    successor = slot.preflight(episode_dir, packages=packages, model_tiers=model_tiers)
    if client.mode is not Mode.REPLAY and (
        registration is not None
        or slot.episode.startswith("eval-")
        or episode_dir.name.startswith("eval-")
    ):
        pin = require_registration(registration)
        pin.check(
            episode_dir,
            run_id=spec.run_id,
            episode=slot.episode,
            condition=slot.condition,
            replicate=slot.replicate,
            code_commit=spec.code_commit,
            settings={
                "reference": spec.model_dump(mode="json"),
                "successor_model": successor,
                "experiment": experiment.model_dump(mode="json"),
                "run_limits": client.limits.model_dump(mode="json"),
                "memory_implementation": f"{type(memory).__module__}.{type(memory).__qualname__}",
                "intervention": draft_intervention.fingerprint
                if draft_intervention
                else None,
            },
        )
    family = slot.condition.removesuffix("-flagship")
    required = {slot.model, successor}
    if client.mode is not Mode.REPLAY and any(
        client.route_family(model) != family for model in required
    ):
        raise ValueError("reference and successor routes must match the named family")
    if (meaning := experiment.meaning_model) is not None:
        required.add(meaning)
        families = {f for f, tiers in model_tiers.items() if meaning in tiers.values()}
        if len(families) != 1 or (
            client.mode is not Mode.REPLAY
            and client.route_family(meaning) not in families
        ):
            raise ValueError("meaning checker requires its planned model and route")
    if not required <= client.prices.keys():
        raise ValueError("each reference and checker model needs a configured price")
    run = _BoundRun(
        run_id=spec.run_id,
        condition=slot.condition,
        episode_id=slot.episode,
        replicate=slot.replicate,
        initial_model=slot.model,
        successor_model=successor,
        effort=spec.effort,
        code_commit=spec.code_commit,
        package_sha256=slot.package_sha256,
        memory_implementation=f"{type(memory).__module__}.{type(memory).__qualname__}",
        memory_policy_sha256=spec.memory_policy_sha256,
    )
    return await run_episode(
        episode_dir,
        run_dir,
        spec=run,
        experiment=experiment,
        memory=memory,
        checker=checker,
        client=client,
        draft_intervention=draft_intervention,
    )
