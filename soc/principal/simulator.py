"""Answer individual questions from an isolated key and cache answers across runs."""

import hashlib
import json
import sqlite3
import unicodedata
from asyncio import Lock
from collections.abc import Awaitable, Callable
from contextlib import closing
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from soc.episode import BriefChange, NonBlank, Record, read_yaml
from soc.ledger.models import Actor, BriefChanged, Event, PrincipalAnswered
from soc.ledger.store import Ledger
from soc.providers.client import configured_credentials, ensure_no_credentials

type Fallback = Callable[[str], Awaitable[str | None]]


class PreferenceAnswer(Record):
    id: NonBlank
    answer: NonBlank
    question_aliases: Annotated[list[NonBlank], Field(min_length=2, max_length=3)]


class AnswerKey(Record):
    answers: dict[NonBlank, NonBlank] = Field(default_factory=dict)
    preferences: list[PreferenceAnswer] = Field(default_factory=list)


NO_STATED_PREFERENCE = "No stated preference; follow the brief"
MAIN_POLICY = "principal-main-v1"


class UnansweredQuestion(LookupError):
    """The key and fallback have no answer to the requested question."""


def normalize_question(question: str) -> str:
    normal = " ".join(unicodedata.normalize("NFKC", question).casefold().split())
    if not normal:
        raise ValueError("principal question cannot be blank")
    return normal


class PrincipalSimulator:
    """One episode's principal. Reuse a cache path across experimental conditions."""

    @staticmethod
    def validate_key(key: AnswerKey) -> dict[str, str]:
        entries = [
            *key.answers.items(),
            *(
                (question, row.answer)
                for row in key.preferences
                for question in row.question_aliases
            ),
        ]
        answers = {normalize_question(q): answer for q, answer in entries}
        if len(answers) != len(entries) or len(
            {row.id for row in key.preferences}
        ) != len(key.preferences):
            raise ValueError("answer key has duplicate normalized questions")
        return answers

    def __init__(
        self,
        key_path: Path,
        cache_path: Path,
        *,
        episode_id: str,
        actor: Actor,
        fallback: Fallback | None = None,
        profile: Literal["main", "fixture"] = "main",
    ) -> None:
        if actor.role != "principal" or not episode_id.strip():
            raise ValueError("a principal actor and episode ID are required")
        if profile not in {"main", "fixture"} or (
            profile == "main" and fallback is not None
        ):
            raise ValueError("main principal profile forbids fallback callbacks")
        key = read_yaml(key_path, AnswerKey)
        self._answers = self.validate_key(key)
        # Fixture mode retains the old behavioral fingerprint. Main mode binds the
        # new unmatched-answer policy so old fallback cache entries cannot leak in.
        encoded = json.dumps(
            self._answers
            if profile == "fixture"
            else {
                "policy": MAIN_POLICY,
                "answers": self._answers,
                "unmatched": NO_STATED_PREFERENCE,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        ensure_no_credentials(configured_credentials(), encoded)
        self.fingerprint = hashlib.sha256(encoded.encode()).hexdigest()
        self._path = cache_path
        self._episode_id = episode_id
        self._actor = actor
        self._fallback = fallback
        self._profile = profile
        self._lock = Lock()
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(cache_path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS answer_keys (episode TEXT PRIMARY KEY, sha256 TEXT NOT NULL)"
            )
            db.execute(
                "INSERT OR IGNORE INTO answer_keys VALUES (?, ?)",
                (episode_id, self.fingerprint),
            )
            prior = db.execute(
                "SELECT sha256 FROM answer_keys WHERE episode = ?", (episode_id,)
            ).fetchone()
            if prior[0] != self.fingerprint:
                raise ValueError(
                    "the answer key changed for this episode's shared cache"
                )
            db.execute(
                "CREATE TABLE IF NOT EXISTS answers ("
                "episode TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL, "
                "PRIMARY KEY (episode, question))"
            )

    @property
    def actor(self) -> Actor:
        return self._actor

    def _check_principal(self, ledger: Ledger) -> None:
        if ledger.authority is None or ledger.authority.principal != self._actor.agent:
            raise ValueError("the simulator must be the registered operation principal")

    async def answer(
        self, ledger: Ledger, question_id: str, question: str, *, chunk_id: str
    ) -> str:
        """Log each answered logical request, including answers served from cache."""
        self._check_principal(ledger)
        answer = await self.resolve(question_id, question)
        ledger.record(self._actor, answer, chunk_id=chunk_id)
        return answer.answer

    async def resolve(self, question_id: str, question: str) -> PrincipalAnswered:
        """Return one cached answer for the caller's auditable request."""
        normalized = normalize_question(question)
        ensure_no_credentials(configured_credentials(), question)
        identity = (self._episode_id, normalized)
        async with self._lock:
            with closing(sqlite3.connect(self._path)) as db:
                row = db.execute(
                    "SELECT answer FROM answers WHERE episode = ? AND question = ?",
                    identity,
                ).fetchone()
                if row is None:
                    answer = self._answers.get(normalized)
                    if answer is None and self._profile == "main":
                        answer = NO_STATED_PREFERENCE
                    elif answer is None and self._fallback is not None:
                        answer = await self._fallback(normalized)
                    if answer is None or not answer.strip():
                        raise UnansweredQuestion(normalized)
                    ensure_no_credentials(configured_credentials(), answer)
                    with db:
                        db.execute(
                            "INSERT OR IGNORE INTO answers VALUES (?, ?, ?)",
                            (*identity, answer),
                        )
                        row = db.execute(
                            "SELECT answer FROM answers WHERE episode = ? AND question = ?",
                            identity,
                        ).fetchone()
                assert row is not None
                response: str = row[0]
        return PrincipalAnswered(
            question_id=question_id,
            answer=response,
            question_hash=hashlib.sha256(normalized.encode()).hexdigest(),
        )

    def issue_brief_change(
        self, ledger: Ledger, change: BriefChange, *, after_chunk: int
    ) -> Event:
        """Issue the public scheduled clauses through the principal's ledger authority."""
        self._check_principal(ledger)
        return ledger.record(
            self._actor,
            BriefChanged(
                clauses={clause.id: clause.text for clause in change.clauses},
                after_chunk=after_chunk,
            ),
        )
