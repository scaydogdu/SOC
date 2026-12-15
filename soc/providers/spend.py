"""Persistent USD reservations for all physical requests in a live campaign."""

import sqlite3
from collections.abc import Collection
from contextlib import closing
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from soc.providers.models import ProviderRequestError, Reply

_NANOS = 1_000_000_000


class SpendBoundError(ProviderRequestError):
    """Provider-reported usage exceeded the configured billing envelope."""


class SpendRate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)

    max_input_tokens: int = Field(gt=0)
    max_output_tokens: int = Field(gt=0)
    input_per_million: Decimal = Field(gt=0, le=10_000)
    output_per_million: Decimal = Field(gt=0, le=10_000)

    def charge(self, input_tokens: int, output_tokens: int) -> int:
        dollars = (
            input_tokens * self.input_per_million
            + output_tokens * self.output_per_million
        ) / 1_000_000
        return int((dollars * _NANOS).to_integral_value(rounding=ROUND_CEILING))


class SpendGuard:
    """Reserve the documented worst case before sending a paid request."""

    def __init__(
        self,
        path: Path,
        cap_usd: Decimal,
        rates: dict[str, SpendRate],
        *,
        session_ceiling_usd: Decimal | None = None,
    ) -> None:
        if not cap_usd.is_finite() or not Decimal(0) < cap_usd <= Decimal(100_000):
            raise ValueError("spend cap must be a positive finite USD amount")
        self.path = path
        self.cap = int((cap_usd * _NANOS).to_integral_value(rounding=ROUND_FLOOR))
        # A short-lived ceiling on total ledger commitments allows an operator
        # to stop early without permanently binding resumable pre-check IDs.
        self._ceiling = self.cap
        if session_ceiling_usd is not None:
            if (
                not session_ceiling_usd.is_finite()
                or not 0 < session_ceiling_usd <= cap_usd
            ):
                raise ValueError(
                    "session ceiling must be positive and within the campaign cap"
                )
            self._ceiling = int(
                (session_ceiling_usd * _NANOS).to_integral_value(rounding=ROUND_FLOOR)
            )
        self._rates = rates.copy()
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "CREATE TABLE IF NOT EXISTS cap (id INTEGER PRIMARY KEY CHECK (id = 1), "
                "amount INTEGER NOT NULL)"
            )
            db.execute("INSERT OR IGNORE INTO cap VALUES (1, ?)", (self.cap,))
            (stored_cap,) = db.execute("SELECT amount FROM cap WHERE id = 1").fetchone()
            self._require_cap(stored_cap)
            db.execute(
                "CREATE TABLE IF NOT EXISTS charges (id INTEGER PRIMARY KEY, "
                "run_id TEXT NOT NULL, call_id TEXT NOT NULL, model TEXT NOT NULL, "
                "amount INTEGER NOT NULL, state TEXT NOT NULL, "
                "input_bound INTEGER, output_bound INTEGER, outcome TEXT)"
            )
            columns = {column[1] for column in db.execute("PRAGMA table_info(charges)")}
            for name, sql_type in (
                ("input_bound", "INTEGER"),
                ("output_bound", "INTEGER"),
                ("outcome", "TEXT"),
            ):
                if name not in columns:
                    db.execute(f"ALTER TABLE charges ADD COLUMN {name} {sql_type}")
            db.execute(
                "CREATE TABLE IF NOT EXISTS run_budgets ("
                "label TEXT PRIMARY KEY NOT NULL, amount INTEGER NOT NULL CHECK (amount > 0))"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS run_budget_members ("
                "run_id TEXT PRIMARY KEY NOT NULL, "
                "budget_label TEXT NOT NULL REFERENCES run_budgets(label))"
            )

    def _require_cap(self, stored: int) -> None:
        if stored != self.cap:
            raise ValueError(
                "campaign config differs from the stored spend cap; use spend set-cap "
                "for an approved change and match the config to the stored cap"
            )

    @staticmethod
    def _budget_committed(db: sqlite3.Connection, label: str) -> int:
        (amount,) = db.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM charges WHERE run_id IN "
            "(SELECT run_id FROM run_budget_members WHERE budget_label = ?)",
            (label,),
        ).fetchone()
        return int(amount)

    def register_run_budget(
        self, label: str, cap_usd: Decimal, run_ids: Collection[str]
    ) -> None:
        """Persist an immutable additional cap shared by these exact run IDs."""
        if not label or label != label.strip():
            raise ValueError("run budget label must be nonempty and trimmed")
        if (
            isinstance(run_ids, str)
            or not run_ids
            or any(not run_id or run_id != run_id.strip() for run_id in run_ids)
        ):
            raise ValueError("run budget requires nonempty, trimmed run IDs")
        if not cap_usd.is_finite() or not Decimal(0) < cap_usd <= Decimal(100_000):
            raise ValueError("run budget cap must be a positive finite USD amount")
        numerator, denominator = cap_usd.as_integer_ratio()
        cap_nanos, remainder = divmod(numerator * _NANOS, denominator)
        if remainder:
            raise ValueError("run budget cap must represent whole nanodollars")
        members = set(run_ids)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            (stored_cap,) = db.execute("SELECT amount FROM cap WHERE id = 1").fetchone()
            self._require_cap(stored_cap)
            existing = db.execute(
                "SELECT amount FROM run_budgets WHERE label = ?", (label,)
            ).fetchone()
            if existing is not None:
                existing_members = {
                    run_id
                    for (run_id,) in db.execute(
                        "SELECT run_id FROM run_budget_members WHERE budget_label = ?",
                        (label,),
                    )
                }
                if existing[0] != cap_nanos or existing_members != members:
                    raise ValueError(
                        "registered run budget amount and membership are immutable"
                    )
                return

            db.execute("INSERT INTO run_budgets VALUES (?, ?)", (label, cap_nanos))
            try:
                db.executemany(
                    "INSERT INTO run_budget_members VALUES (?, ?)",
                    ((run_id, label) for run_id in sorted(members)),
                )
            except sqlite3.IntegrityError as error:
                raise ValueError(
                    "a run ID already belongs to another budget"
                ) from error
            if self._budget_committed(db, label) > cap_nanos:
                raise ValueError(
                    "committed run spend already exceeds the proposed budget"
                )

    def reserve(
        self,
        run_id: str,
        call_id: str,
        model: str,
        *,
        input_bound: int,
        output_bound: int,
    ) -> int | None:
        rate = self._rates[model]
        if not (
            0 < input_bound <= rate.max_input_tokens
            and 0 < output_bound <= rate.max_output_tokens
        ):
            raise SpendBoundError(
                f"request bounds exceed the positive configured token limits for {model}"
            )
        amount = rate.charge(input_bound, output_bound)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self._require_cap(
                db.execute("SELECT amount FROM cap WHERE id = 1").fetchone()[0]
            )
            spent, breached = db.execute(
                "SELECT COALESCE(SUM(amount), 0), "
                "COALESCE(MAX(state = 'bound_exceeded'), 0) FROM charges"
            ).fetchone()
            if breached or spent + amount > self._ceiling:
                return None
            budget = db.execute(
                "SELECT label, amount FROM run_budgets JOIN run_budget_members "
                "ON label = budget_label WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            if budget is not None:
                label, cap_nanos = budget
                if self._budget_committed(db, label) + amount > cap_nanos:
                    return None
            cursor = db.execute(
                "INSERT INTO charges (run_id, call_id, model, amount, state, input_bound, output_bound) "
                "VALUES (?, ?, ?, ?, 'reserved', ?, ?)",
                (run_id, call_id, model, amount, input_bound, output_bound),
            )
            assert cursor.lastrowid is not None
            return cursor.lastrowid

    def settle(self, reservation: int, model: str, reply: Reply) -> None:
        rate = self._rates[model]
        amount = rate.charge(reply.input_tokens, reply.output_tokens)
        state = "reserved"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT amount, input_bound, output_bound FROM charges "
                "WHERE id = ? AND model = ? AND state = 'reserved'",
                (reservation, model),
            ).fetchone()
            if row is None:
                raise RuntimeError("invalid or already settled spend reservation")
            reserved, input_bound, output_bound = row
            if reply.usage_reported:
                exceeded = (
                    reply.input_tokens > (input_bound or rate.max_input_tokens)
                    or reply.output_tokens > (output_bound or rate.max_output_tokens)
                    or amount > reserved
                )
                state = "bound_exceeded" if exceeded else "settled"
            db.execute(
                "UPDATE charges SET amount = ?, state = ?, outcome = ? WHERE id = ?",
                (
                    reserved if state == "reserved" else amount,
                    state,
                    reply.outcome,
                    reservation,
                ),
            )
        if state == "bound_exceeded":
            raise SpendBoundError(
                f"provider usage exceeded the configured bound for {model}"
            )

    def summary(self) -> dict[str, float | int | bool]:
        with closing(sqlite3.connect(self.path)) as db:
            metered, held, count, breached = db.execute(
                "SELECT COALESCE(SUM(CASE WHEN state != 'reserved' THEN amount END), 0), "
                "COALESCE(SUM(CASE WHEN state = 'reserved' THEN amount END), 0), "
                "COUNT(*), COALESCE(MAX(state = 'bound_exceeded'), 0) FROM charges"
            ).fetchone()
        return {
            "cap_usd": self.cap / _NANOS,
            "metered_upper_estimate_usd": metered / _NANOS,
            "unsettled_reservations_usd": held / _NANOS,
            "reserved_attempts": count,
            "bound_exceeded": bool(breached),
        }
