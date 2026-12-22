"""Onboarding profile extraction (DIP-45): drafts, language model calls and confirmation.

The proposal lives in `onboarding_drafts` and nothing that matches reads that table: the
eligibility results, the eligibility report and the roadmap read `applicant_profiles` only, and
`confirm` is the one way from a draft to that table (through the same code as PUT /profile).
Every call to the language model is recorded in `onboarding_extractions` with the model name,
version and the model that served it, but no text.
"""

from datetime import date
from typing import List, Optional, Tuple

import psycopg
from psycopg.types.json import Jsonb

from app.domain import onboarding as rules
from app.llm import LLMClient, LLMError, LLMRequest
from app.llm.base import CallRecord
from app.repositories.profiles import ProfileRepository
from app.repositories.users import User
from app.schemas.onboarding import DraftOut
from app.schemas.profile import ProfileIn, ProfileOut
from app.services.profiles import save_and_recompute

# Calls to the language model per applicant per hour; failed calls count too.
EXTRACTIONS_PER_HOUR = 20


class NoDraft(LookupError):
    """The applicant has no open draft."""


class TooManyExtractions(Exception):
    """The hourly limit of extractions is reached."""


class IncompleteProfile(ValueError):
    def __init__(self, missing: List[str]):
        super().__init__("Required fields are missing: %s" % ", ".join(missing))
        self.missing = missing


class UnreadableAnswer(LLMError):
    """The model answered, but not with the JSON object asked for."""

    code = "invalid_output"
    default_message = "The answer could not be read; please rephrase or fill in the form"


_DRAFT = "SELECT id, proposal, rejected, created_at, updated_at FROM onboarding_drafts "


def _view(row: Optional[dict], saved: Optional[ProfileIn]) -> DraftOut:
    if row is None:
        proposal = rules.empty_proposal(saved)
        status, rejected = "not_started", []
    else:
        proposal, status, rejected = row["proposal"], "open", row["rejected"]
    missing = rules.missing_fields(proposal)
    return DraftOut(
        id=row["id"] if row else None,
        status=status,
        proposal=ProfileIn.model_validate(proposal),
        missing=missing,
        questions=rules.follow_up_questions(missing),
        rejected=rejected,
        ready_to_confirm=row is not None and not missing,
        created_at=row["created_at"] if row else None,
        updated_at=row["updated_at"] if row else None,
    )


def _saved_profile(conn: psycopg.Connection, user_id: int) -> Optional[ProfileIn]:
    saved = ProfileRepository(conn).get(user_id)
    return ProfileIn.model_validate(saved.model_dump(exclude={"updated_at"})) if saved else None


def _open_draft(conn: psycopg.Connection, user_id: int, lock: bool = False) -> Optional[dict]:
    query = _DRAFT + "WHERE user_id = %s AND status = 'open'" + (" FOR UPDATE" if lock else "")
    return conn.execute(query, (user_id,)).fetchone()


def current(conn: psycopg.Connection, user_id: int) -> DraftOut:
    """The open draft, or the starting point (the saved profile) before the first extraction."""
    return _view(_open_draft(conn, user_id), _saved_profile(conn, user_id))


def _ensure_draft(conn: psycopg.Connection, user_id: int) -> dict:
    """The open draft; a new one starts from the saved profile."""
    conn.execute(
        "INSERT INTO onboarding_drafts (user_id, proposal) VALUES (%s, %s) "
        "ON CONFLICT (user_id) WHERE status = 'open' DO NOTHING",
        (user_id, Jsonb(rules.empty_proposal(_saved_profile(conn, user_id)))),
    )
    return _open_draft(conn, user_id, lock=True)


def _check_limit(conn: psycopg.Connection, user_id: int) -> None:
    used = conn.execute(
        "SELECT count(*) AS n FROM onboarding_extractions "
        "WHERE user_id = %s AND at > now() - interval '1 hour'",
        (user_id,),
    ).fetchone()["n"]
    if used >= EXTRACTIONS_PER_HOUR:
        raise TooManyExtractions()


def _record(
    conn: psycopg.Connection,
    user_id: int,
    draft_id: int,
    call: CallRecord,
    outcome: str,
    accepted: List[str] = (),
    rejected: List[str] = (),
) -> None:
    conn.execute(
        "INSERT INTO onboarding_extractions (user_id, draft_id, call_id, provider, model, "
        "model_version, served_model, outcome, duration_ms, accepted_fields, rejected_fields) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (
            user_id,
            draft_id,
            call.call_id,
            call.provider,
            call.model,
            call.model_version,
            call.served_model,
            outcome,
            call.duration_ms,
            list(accepted),
            sorted(set(rejected)),
        ),
    )


def _ask(llm: LLMClient, user: User, text: str) -> Tuple[dict, CallRecord]:
    """Call the model with the redacted text; the parsed answer and the call record."""
    local_part = user.email.split("@", 1)[0]
    system, message = rules.build_prompt(rules.redact(text, known=(user.email, local_part)))
    response = llm.complete(LLMRequest.ask(message, system=system, purpose="onboarding"))
    try:
        return rules.parse_output(response.text), response.call
    except rules.ExtractionOutputError:
        error = UnreadableAnswer(error_type="ExtractionOutputError")
        error.call = response.call
        raise error from None


def extract(conn: psycopg.Connection, llm: LLMClient, user: User, text: str) -> DraftOut:
    """Read profile values from the applicant's text into the open draft.

    Raises TooManyExtractions before calling the model, or an LLMError after recording the
    failed call. Valid values are merged into the proposal; invalid ones are listed with the
    reason and change nothing."""
    draft = _ensure_draft(conn, user.id)
    _check_limit(conn, user.id)
    try:
        raw, call = _ask(llm, user, text)
    except LLMError as error:
        if error.call is not None:
            _record(conn, user.id, draft["id"], error.call, error.code)
        raise
    accepted, rejected = rules.validate_fields(raw)
    try:
        proposal = rules.merge(draft["proposal"], accepted)
    except ValueError:  # the values are valid one by one but not together, e.g. too many
        rejected += [
            rules.Rejected(f, v, "does not fit the rest of the profile")
            for f, v in accepted.items()
        ]
        accepted, proposal = {}, draft["proposal"]
    _record(
        conn,
        user.id,
        draft["id"],
        call,
        "ok",
        accepted=sorted(accepted),
        rejected=[r.field for r in rejected],
    )
    row = conn.execute(
        "UPDATE onboarding_drafts SET proposal = %s, rejected = %s, updated_at = now() "
        "WHERE id = %s RETURNING id, proposal, rejected, created_at, updated_at",
        (Jsonb(proposal), Jsonb([r.as_dict() for r in rejected]), draft["id"]),
    ).fetchone()
    return _view(row, None)


def confirm(
    conn: psycopg.Connection, user_id: int, profile: Optional[ProfileIn], today: date
) -> ProfileOut:
    """The applicant's confirmation: the proposal (or their corrected version of it) becomes the
    profile, eligibility and roadmaps are recomputed, and the draft is closed."""
    with conn.transaction():
        draft = _open_draft(conn, user_id, lock=True)
        if draft is None:
            raise NoDraft()
        final = profile or ProfileIn.model_validate(draft["proposal"])
        missing = rules.missing_fields(final.model_dump(mode="json"))
        if missing:
            raise IncompleteProfile(missing)
        saved = save_and_recompute(conn, user_id, final, today)
        conn.execute(
            "UPDATE onboarding_drafts SET status = 'confirmed', proposal = %s, "
            "confirmed_at = now(), updated_at = now() WHERE id = %s",
            (Jsonb(final.model_dump(mode="json")), draft["id"]),
        )
    return saved


def discard(conn: psycopg.Connection, user_id: int) -> None:
    gone = conn.execute(
        "DELETE FROM onboarding_drafts WHERE user_id = %s AND status = 'open' RETURNING id",
        (user_id,),
    ).fetchone()
    if gone is None:
        raise NoDraft()
