"""Advisor answers with mandatory citations (DIP-48): mapping, retrieval, the model call with
only the retrieved passages, citation checks, and sources with verification dates. The model is a
fake."""
# ruff: noqa: F811  (fixtures imported from another test module are used as arguments)

import re
from datetime import date, timedelta

import jsonschema
import pytest

from app.domain.advisor import (
    build_prompt,
    match_programme,
    narrow_to_named_tests,
    requirement_types,
    retrieval_query,
)
from app.dependencies import get_today
from app.llm import (
    FakeProvider,
    LLMClient,
    LLMConfigurationError,
    LLMRefused,
    LLMUnavailable,
    MemoryRecorder,
    ModelConfig,
)
from app.main import app
from app.routers import advisor as advisor_router
from app.services import knowledge
from test_eligibility_endpoint import (  # noqa: F401  (fixtures)
    TODAY,
    client,
    me,
    requirements,
    user,
    world,
)

# --- the pure rules ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "question, kinds",
    [
        ("What GPA do I need?", ("gpa_min",)),
        ("Is IELTS 6.5 enough? Do you take TOEFL?", ("language_min",)),
        ("When is the application deadline?", ("deadline",)),
        ("Do I need the GRE and work experience?", ("exam_required", "work_experience_min")),
        ("Which documents and transcripts do I upload?", ("documents_ready",)),
        ("Tell me about the campus", ()),
    ],
)
def test_the_question_is_mapped_to_requirement_types(question, kinds):
    assert requirement_types(question) == kinds


def test_the_programme_is_taken_from_the_question_when_exactly_one_is_named():
    programmes = [
        (1, "MSc Data Science", "example-msc-data-science"),
        (2, "MSc Artificial Intelligence", "example-msc-ai"),
    ]
    assert match_programme("GPA for the msc data science?", programmes) == 1
    assert match_programme("what about example-msc-ai", programmes) == 2
    assert match_programme("MSc Data Science or MSc Artificial Intelligence?", programmes) is None
    assert match_programme("What GPA do I need?", programmes) is None


def test_the_retrieval_query_has_words_only_and_no_search_operators():
    assert retrieval_query("What IELTS score do I need?") == "what or ielts or score or need"
    query = retrieval_query('IELTS -GPA "quoted" OR (x) & y | z <-> w')
    assert "-" not in query and '"' not in query and "&" not in query and "(" not in query
    assert retrieval_query("?? 1 2") == ""
    assert len(retrieval_query(" ".join("word%d" % i for i in range(40))).split(" or ")) == 12


def test_the_prompt_holds_the_question_and_only_the_given_passages():
    system, message = build_prompt("What GPA?", [(12, "GPA at least 3.5."), (13, "Apply by May.")])
    assert "Question: What GPA?" in message
    assert "[C12] GPA at least 3.5." in message and "[C13] Apply by May." in message
    assert message.count("[C") == 2
    assert "ONLY" in system and "NO_ANSWER" in system and "[C12]" in system


class _Passage:
    def __init__(self, text):
        self.text = text


def test_a_question_about_one_language_test_drops_the_passages_about_the_other():
    ielts, toefl, gpa = _Passage("IELTS at least 6.5"), _Passage("TOEFL iBT 90"), _Passage("GPA 3.5")
    both = [ielts, toefl, gpa]
    assert narrow_to_named_tests("What IELTS score do I need?", both) == [ielts, gpa]
    assert narrow_to_named_tests("Is TOEFL accepted?", both) == [toefl, gpa]
    assert narrow_to_named_tests("IELTS or TOEFL?", both) == both
    assert narrow_to_named_tests("Which English test?", both) == both
    assert narrow_to_named_tests("What IELTS score do I need?", [toefl]) == []


# --- the endpoint -----------------------------------------------------------------------------


@pytest.fixture
def llm():
    provider = FakeProvider(default=None, served_model="fake-model-2026")
    recorder = MemoryRecorder()
    provider.recorder = recorder
    app.dependency_overrides[advisor_router.llm_client] = lambda: LLMClient(
        provider, ModelConfig("model-x", "v1", 4000), recorder
    )
    yield provider
    app.dependency_overrides.pop(advisor_router.llm_client, None)


@pytest.fixture
def built(conn, world, requirements):
    """The verified requirements plus a verified deadline, chunked on TODAY."""
    conn.execute(
        "INSERT INTO deadlines (programme_id, source_id, kind, label, operator, due_date, "
        "pathway, status, verified_at, valid_until) VALUES (%s, %s, 'application', "
        "'Application deadline', 'lte', '2027-02-01', 'Standard entry', 'verified', %s, %s)",
        (world["programme"], world["tier1"], TODAY - timedelta(days=30), date(2027, 8, 31)),
    )
    knowledge.sync(conn, TODAY)
    return world


def chunk_of(conn, requirement):
    return conn.execute(
        "SELECT id FROM knowledge_chunks WHERE requirement_id = %s", (requirement,)
    ).fetchone()["id"]


def cite_first(template):
    """A scripted reply that cites the first passage of the request it answers."""

    def reply(request):
        first = re.search(r"\[C(\d+)\]", request.messages[0].content).group(1)
        return template.replace("{id}", first)

    return reply


def ask(client, headers, question, expected=200, **extra):
    response = client.post("/advisor/ask", json={"question": question, **extra}, headers=headers)
    assert response.status_code == expected, response.text
    return response.json()


def test_an_answer_shows_its_sources_and_verification_dates(
    client, conn, me, built, llm, requirements
):
    llm._steps.append(cite_first("You need IELTS 6.5 overall, no section below 6 [C{id}]."))
    body = ask(client, me[1], "What IELTS score do I need for MSc Data Science?")
    assert body["status"] == "answered" and "[C" in body["answer"]
    (source,) = body["sources"]
    assert source["chunk_id"] == chunk_of(conn, requirements["ielts"])
    assert source["source_url"] == "https://example.edu/admissions" and source["source_tier"] == 1
    assert source["verified_at"] == str(TODAY - timedelta(days=30))
    assert source["valid_until"] == str(TODAY + timedelta(days=60))
    assert source["kind"] == "requirement" and source["record_kind"] == "language_min"
    assert "IELTS at least 6.5" in source["text"]
    assert body["scope"] == {
        "programme_id": built["programme"],
        "programme_name": "MSc Data Science",
        "requirement_types": ["language_min"],
        "widened": False,
    }
    assert body["official_url"] == "https://example.edu/msc"
    assert body["call_id"]


def test_every_cited_marker_has_a_source_with_a_date(client, me, built, llm):
    llm._steps.append(
        lambda r: (
            "GPA at least 3.5 [C%s]. IELTS 6.5 [C%s]."
            % tuple(re.findall(r"\[C(\d+)\]", r.messages[-1].content)[:2])
        )
    )
    body = ask(client, me[1], "What do I need: GPA or IELTS?")
    ids = [int(i) for i in re.findall(r"\[C(\d+)\]", body["answer"])]
    assert ids and sorted(set(ids)) == sorted(s["chunk_id"] for s in body["sources"])
    assert all(s["verified_at"] and s["source_url"] for s in body["sources"])


def test_a_deadline_question_is_answered_from_the_deadline_chunk(client, me, built, llm):
    llm._steps.append(cite_first("Apply by 1 February 2027 [C{id}]."))
    body = ask(client, me[1], "When is the deadline for MSc Data Science?")
    assert body["scope"]["requirement_types"] == ["deadline"]
    (source,) = body["sources"]
    assert source["kind"] == "deadline" and source["valid_until"] == "2027-08-31"


def test_the_model_gets_the_question_and_only_the_retrieved_verified_passages(
    client, conn, me, built, llm, requirements
):
    llm._steps.append(cite_first("GPA at least 3.5 [C{id}]."))
    ask(client, me[1], "What GPA do I need for the MSc Data Science?")
    ((request, model, _),) = llm.requests
    text = request.messages[0].content
    assert request.purpose == "advisor" and model == "model-x"
    assert text.count("[C") == 1 and "GPA at least 3.5" in text
    # The unverified, stale, conflicting and expired GPA rules (3.0) never reach the model.
    assert "at least 3 " not in text and "3.0" not in text
    assert len(request.messages) == 1


def test_nothing_verified_means_no_model_call_and_a_pointer_to_the_official_page(
    client, conn, me, built, llm, requirements
):
    # Not synced: the chunks still exist, but retrieval checks the live records and refuses.
    conn.execute("UPDATE requirements SET status = 'stale' WHERE status = 'verified'")
    conn.execute("UPDATE deadlines SET status = 'stale'")
    body = ask(client, me[1], "What GPA do I need for MSc Data Science?")
    assert llm.requests == []
    # The fixture has a Conflict GPA rule as well; Conflict is stated first.
    assert body["status"] == "record_conflict" and body["sources"] == []
    assert "Conflict" in body["answer"] and "https://example.edu/msc" in body["answer"]
    assert body["call_id"] is None


@pytest.mark.parametrize("status", ["unverified", "stale", "missing", "conflict"])
def test_a_record_that_is_not_verified_is_never_cited_or_sent(client, conn, me, world, llm, status):
    """A programme whose only GPA rule is not verified: the advisor refuses."""
    source = "tier2" if status == "unverified" else "tier1"
    from test_eligibility_endpoint import add_requirement

    add_requirement(conn, world, "Minimum GPA", "gpa_min", 3.5, status=status, source=source)
    knowledge.sync(conn, TODAY)
    body = ask(client, me[1], "What GPA do I need?", programme_id=world["programme"])
    expected = {"stale": "record_stale", "conflict": "record_conflict"}.get(status)
    assert body["status"] == (expected or "no_verified_sources")
    assert body["sources"] == [] and llm.requests == []


def test_a_validity_window_that_ended_means_no_answer(client, me, built, llm):
    llm._steps.append(cite_first("IELTS 6.5 [C{id}]."))
    last_day = TODAY + timedelta(days=60)  # the requirements' valid_until
    app.dependency_overrides[get_today] = lambda: last_day
    assert ask(client, me[1], "What IELTS score do I need?")["status"] == "answered"
    app.dependency_overrides[get_today] = lambda: last_day + timedelta(days=1)
    body = ask(client, me[1], "What IELTS score do I need?", programme_id=built["programme"])
    assert body["status"] == "record_stale" and len(llm.requests) == 1


def test_no_answer_from_the_model_is_a_refusal_with_no_sources(client, me, built, llm):
    llm._steps.append("NO_ANSWER")
    body = ask(client, me[1], "What IELTS score do I need?", programme_id=built["programme"])
    assert body["status"] == "not_answerable" and body["sources"] == []
    assert body["official_url"] == "https://example.edu/msc"
    assert body["official_url"] in body["answer"]
    assert "[C" not in body["answer"]


def test_an_uncited_answer_is_retried_once_then_shown_if_it_is_fixed(client, me, built, llm):
    llm._steps.extend(["You need IELTS 6.5.", cite_first("You need IELTS 6.5 [C{id}].")])
    body = ask(client, me[1], "What IELTS score do I need?")
    assert body["status"] == "answered" and len(body["sources"]) == 1
    assert len(llm.requests) == 2
    retry = llm.requests[1][0]
    assert [m.role for m in retry.messages] == ["user", "assistant", "user"]
    assert "cites no passage" in retry.messages[-1].content
    assert len(llm.recorder.calls) == 2


@pytest.mark.parametrize(
    "bad",
    [
        "You need IELTS 6.5.",
        "IELTS 6.5 [C999999].",
        "IELTS 6.5 [source: the website].",
        "I think you need a score of 7.",
    ],
)
def test_an_answer_that_never_cites_properly_is_never_shown(client, me, built, llm, bad):
    llm._steps.extend([bad, bad])
    body = ask(client, me[1], "What IELTS score do I need?")
    assert body["status"] == "invalid_citation" and body["sources"] == []
    assert bad not in body["answer"] and len(llm.requests) == 2


def test_a_cut_off_answer_is_not_shown(client, me, built, llm):
    from app.llm import ProviderReply

    cut = cite_first("IELTS 6.5 [C{id}].")
    llm._steps.extend([lambda r: ProviderReply(cut(r), "max_tokens"), "IELTS 6.5 [C1]"])
    body = ask(client, me[1], "What IELTS score do I need?")
    assert body["status"] == "invalid_citation"


def test_a_question_that_cannot_be_mapped_is_still_answered_from_verified_passages(
    client, me, built, llm
):
    llm._steps.append(cite_first("A verified record exists for this [C{id}]."))
    body = ask(client, me[1], "Tell me about requirements for entry")
    assert body["scope"]["requirement_types"] == [] and body["scope"]["programme_id"] is None


def test_the_search_is_widened_when_the_mapped_types_find_nothing(client, me, built, llm):
    llm._steps.append(cite_first("A verified record exists for this [C{id}]."))
    body = ask(client, me[1], "What work experience or deadline applies for this application?")
    assert body["scope"]["widened"] is False and body["status"] == "answered"
    llm._steps.append(cite_first("A verified record exists for this [C{id}]."))
    widened = ask(client, me[1], "What transcripts must I send before the application deadline?")
    assert widened["scope"]["requirement_types"] == ["documents_ready", "deadline"]


def test_the_email_and_name_of_the_applicant_never_reach_the_model(client, me, built, llm):
    llm._steps.append(cite_first("IELTS 6.5 [C{id}]."))
    ask(client, me[1], "I am applicant@example.com, call +7 701 123 45 67. What IELTS score?")
    text = llm.requests[0][0].messages[0].content
    assert "applicant@example.com" not in text and "123 45 67" not in text


# --- errors and access ------------------------------------------------------------------------


def test_model_failures_are_503_or_502_and_say_nothing_about_the_answer(client, me, built, llm):
    llm._steps.append(LLMUnavailable())
    response = client.post("/advisor/ask", json={"question": "IELTS?"}, headers=me[1])
    assert response.status_code == 503 and response.json()["detail"]["retryable"] is True
    llm._steps.append(LLMRefused())
    response = client.post("/advisor/ask", json={"question": "IELTS?"}, headers=me[1])
    assert response.status_code == 502 and "answer" not in response.json()


def test_an_unconfigured_model_is_503(client, me, built, monkeypatch):
    def unconfigured():
        raise LLMConfigurationError("LLM_PROVIDER is not set")

    monkeypatch.setattr(advisor_router, "get_llm_client", unconfigured)
    response = client.post("/advisor/ask", json={"question": "IELTS?"}, headers=me[1])
    assert response.status_code == 503


def test_an_unknown_programme_is_404_and_bad_bodies_are_422(client, me, built, llm):
    assert ask(client, me[1], "IELTS?", expected=404, programme_id=999999)
    for body in (
        {},
        {"question": ""},
        {"question": "x" * 501},
        {"question": "IELTS?", "programme_id": 0},
        {"question": "IELTS?", "extra": 1},
    ):
        assert client.post("/advisor/ask", json=body, headers=me[1]).status_code == 422
    assert llm.requests == []


def test_only_applicants_can_ask(client, conn, me, built, llm):
    _, admin = user(conn, "admin@example.com", "administrator")
    body = {"question": "IELTS?"}
    assert client.post("/advisor/ask", json=body, headers=admin).status_code == 403
    assert client.post("/advisor/ask", json=body).status_code == 401
    assert llm.requests == []


def test_responses_match_the_openapi_schema(client, me, built, llm):
    spec = app.openapi()
    assert "/advisor/ask" in spec["paths"]
    llm._steps.append(cite_first("IELTS 6.5 [C{id}]."))
    answered = ask(client, me[1], "What IELTS score do I need?")
    llm._steps.append("NO_ANSWER")
    refused = ask(client, me[1], "What IELTS score do I need?")
    for body in (answered, refused):
        jsonschema.validate(
            body, {"$ref": "#/components/schemas/AdvisorReply", "components": spec["components"]}
        )


def test_an_ielts_question_does_not_send_or_mention_the_toefl_record(
    client, conn, me, built, llm, requirements
):
    from test_eligibility_endpoint import add_requirement

    add_requirement(conn, built, "TOEFL iBT 90", "language_min", 90, test="toefl")
    knowledge.sync(conn, TODAY)
    llm._steps.append(cite_first("IELTS at least 6.5 [C{id}]."))
    body = ask(client, me[1], "What IELTS score do I need for the MSc Data Science?")
    ((request, _, _),) = llm.requests
    text = request.messages[0].content
    assert "IELTS" in text and "TOEFL" not in text
    assert all("TOEFL" not in s["text"] for s in body["sources"])
