"""Advisor chat history (DIP-50): POST /advisor/ask stores the question, the answer, the cited
chunk ids and the refusal flag; conversations can be listed, read and deleted, and go with the
account. Integration tests through the API with a fake language model."""
# ruff: noqa: F811  (fixtures imported from another test module are used as arguments)

import jsonschema
import pytest
from psycopg import errors

from app.llm import LLMRefused, LLMUnavailable
from app.main import app
from test_advisor import ask, built, chunk_of, cite_first, llm  # noqa: F401  (fixtures)
from test_eligibility_endpoint import (  # noqa: F401  (fixtures)
    client,
    me,
    requirements,
    user,
    world,
)

QUESTION = "What IELTS score do I need for MSc Data Science?"


def stored(conn, conversation_id):
    return conn.execute(
        "SELECT author, body, status, refused, cited_chunk_ids, programme_id, call_id "
        "FROM messages WHERE conversation_id = %s ORDER BY id",
        (conversation_id,),
    ).fetchall()


def count(conn, table):
    return conn.execute("SELECT count(*) AS n FROM %s" % table).fetchone()["n"]


def answered(llm, text="You need IELTS 6.5 overall [C{id}]."):
    llm._steps.append(cite_first(text))


# --- what POST /advisor/ask stores --------------------------------------------------------------


def test_an_answer_is_stored_with_the_question_and_its_cited_chunks(
    client, conn, me, built, llm, requirements
):
    answered(llm)
    body = ask(client, me[1], QUESTION)
    assert body["status"] == "answered"
    question, answer = stored(conn, body["conversation_id"])
    assert (question["author"], question["body"], question["refused"]) == ("user", QUESTION, False)
    assert question["status"] is None and question["cited_chunk_ids"] == []
    assert answer["author"] == "assistant" and answer["body"] == body["answer"]
    assert (answer["status"], answer["refused"]) == ("answered", False)
    assert answer["cited_chunk_ids"] == [s["chunk_id"] for s in body["sources"]]
    assert answer["cited_chunk_ids"] == [chunk_of(conn, requirements["ielts"])]
    assert answer["programme_id"] == built["programme"] == question["programme_id"]
    assert answer["call_id"] == body["call_id"]
    ids = conn.execute(
        "SELECT id FROM messages WHERE conversation_id = %s ORDER BY id", (body["conversation_id"],)
    ).fetchall()
    assert [r["id"] for r in ids] == [body["question_id"], body["answer_id"]]


def test_a_refusal_before_the_model_is_stored_with_the_flag_and_no_citations(
    client, conn, me, built, llm
):
    body = ask(client, me[1], "Tell me a joke")
    assert body["status"] == "off_topic" and llm.requests == []
    _, answer = stored(conn, body["conversation_id"])
    assert (answer["status"], answer["refused"], answer["cited_chunk_ids"]) == (
        "off_topic",
        True,
        [],
    )
    assert answer["call_id"] is None and answer["body"] == body["answer"]


def test_a_refusal_after_the_model_keeps_the_call_id_but_nothing_the_model_wrote(
    client, conn, me, built, llm
):
    llm._steps.append("NO_ANSWER")
    body = ask(client, me[1], QUESTION)
    assert body["status"] == "not_answerable"
    _, answer = stored(conn, body["conversation_id"])
    assert answer["refused"] is True and answer["cited_chunk_ids"] == []
    assert answer["call_id"] == body["call_id"] and answer["call_id"]
    assert "NO_ANSWER" not in answer["body"]


def test_the_stored_question_is_the_redacted_one(client, conn, me, built, llm):
    answered(llm)
    body = ask(
        client,
        me[1],
        "My name is Arthur Smith, applicant@example.com, +7 701 123 45 67. " + QUESTION,
    )
    question, _ = stored(conn, body["conversation_id"])
    for private in ("Arthur", "Smith", "applicant@example.com", "701 123 45 67"):
        assert private not in question["body"]
    assert "[name]" in question["body"] and QUESTION in question["body"]
    ((request, _, _),) = llm.requests
    assert question["body"] in request.messages[0].content  # what the model saw


def test_questions_continue_a_conversation(client, conn, me, built, llm):
    answered(llm)
    first = ask(client, me[1], QUESTION)
    second = ask(client, me[1], "Tell me a joke", conversation_id=first["conversation_id"])
    assert second["conversation_id"] == first["conversation_id"]
    assert second["question_id"] > first["answer_id"]
    messages = stored(conn, first["conversation_id"])
    assert [(m["author"], m["refused"]) for m in messages] == [
        ("user", False),
        ("assistant", False),
        ("user", False),
        ("assistant", True),
    ]
    assert count(conn, "conversations") == 1
    third = ask(client, me[1], "Tell me a joke")  # no id: a new conversation
    assert third["conversation_id"] != first["conversation_id"]


def test_another_applicants_conversation_cannot_be_continued(client, conn, me, built, llm):
    answered(llm)
    mine = ask(client, me[1], QUESTION)["conversation_id"]
    _, other = user(conn, "other@example.com")
    response = client.post(
        "/advisor/ask", json={"question": QUESTION, "conversation_id": mine}, headers=other
    )
    assert response.status_code == 404
    assert len(llm.requests) == 1  # checked before the model is called
    assert len(stored(conn, mine)) == 2
    assert (
        client.post(
            "/advisor/ask", json={"question": QUESTION, "conversation_id": 999999}, headers=me[1]
        ).status_code
        == 404
    )


def test_a_conversation_deleted_while_the_model_answers_stores_nothing(
    client, conn, me, built, llm
):
    answered(llm)
    conversation = ask(client, me[1], QUESTION)["conversation_id"]

    def delete_then_answer(request):
        conn.execute("DELETE FROM conversations WHERE id = %s", (conversation,))
        return cite_first("You need IELTS 6.5 overall [C{id}].")(request)

    llm._steps.append(delete_then_answer)
    response = client.post(
        "/advisor/ask",
        json={"question": QUESTION, "conversation_id": conversation},
        headers=me[1],
    )
    assert response.status_code == 404 and count(conn, "messages") == 0


@pytest.mark.parametrize("step, status", [(LLMUnavailable(), 503), (LLMRefused(), 502)])
def test_a_failed_model_call_stores_nothing(client, conn, me, built, llm, step, status):
    llm._steps.append(step)
    response = client.post("/advisor/ask", json={"question": QUESTION}, headers=me[1])
    assert response.status_code == status
    assert count(conn, "conversations") == 0 and count(conn, "messages") == 0


def test_an_unknown_programme_stores_nothing(client, conn, me, built, llm):
    ask(client, me[1], QUESTION, expected=404, programme_id=999999)
    assert count(conn, "conversations") == 0


@pytest.mark.parametrize("conversation_id", [0, -1, "abc"])
def test_an_invalid_conversation_id_is_422(client, me, built, llm, conversation_id):
    response = client.post(
        "/advisor/ask",
        json={"question": QUESTION, "conversation_id": conversation_id},
        headers=me[1],
    )
    assert response.status_code == 422


# --- reading and deleting the history -----------------------------------------------------------


def test_conversations_are_listed_newest_first_and_read_with_their_messages(
    client, conn, me, built, llm
):
    answered(llm)
    first = ask(client, me[1], QUESTION)
    second = ask(client, me[1], "Tell me a joke " + "please " * 20)
    conn.execute(
        "UPDATE conversations SET updated_at = now() - interval '1 day' WHERE id = %s",
        (first["conversation_id"],),
    )
    listed = client.get("/advisor/conversations", headers=me[1]).json()
    assert [c["id"] for c in listed] == [second["conversation_id"], first["conversation_id"]]
    assert listed[1]["title"] == QUESTION and listed[1]["messages"] == 2
    assert len(listed[0]["title"]) == 80 and listed[0]["title"].endswith("…")

    detail = client.get(
        "/advisor/conversations/%d" % first["conversation_id"], headers=me[1]
    ).json()
    question, answer = detail["messages"]
    assert (question["author"], question["body"]) == ("user", QUESTION)
    assert answer["cited_chunk_ids"] == [s["chunk_id"] for s in first["sources"]]
    assert (answer["status"], answer["refused"]) == ("answered", False)
    assert answer["id"] == first["answer_id"]


def test_the_history_is_private(client, conn, me, built, llm):
    answered(llm)
    mine = ask(client, me[1], QUESTION)["conversation_id"]
    _, other = user(conn, "other@example.com")
    assert client.get("/advisor/conversations", headers=other).json() == []
    path = "/advisor/conversations/%d" % mine
    assert client.get(path, headers=other).status_code == 404
    assert client.delete(path, headers=other).status_code == 404
    assert client.delete("/advisor/conversations", headers=other).status_code == 204
    assert len(stored(conn, mine)) == 2


def test_one_conversation_can_be_deleted(client, conn, me, built, llm):
    answered(llm)
    kept = ask(client, me[1], QUESTION)["conversation_id"]
    gone = ask(client, me[1], "Tell me a joke")["conversation_id"]
    path = "/advisor/conversations/%d" % gone
    response = client.delete(path, headers=me[1])
    assert response.status_code == 204 and response.content == b""
    assert client.get(path, headers=me[1]).status_code == 404
    assert client.delete(path, headers=me[1]).status_code == 404
    assert stored(conn, gone) == [] and len(stored(conn, kept)) == 2


def test_the_whole_history_can_be_deleted(client, conn, me, built, llm):
    answered(llm)
    ask(client, me[1], QUESTION)
    ask(client, me[1], "Tell me a joke")
    assert client.delete("/advisor/conversations", headers=me[1]).status_code == 204
    assert client.get("/advisor/conversations", headers=me[1]).json() == []
    assert count(conn, "messages") == 0
    assert client.delete("/advisor/conversations", headers=me[1]).status_code == 204  # again


def test_the_history_is_deleted_with_the_account(client, conn, me, built, llm):
    answered(llm)
    ask(client, me[1], QUESTION)
    _, other = user(conn, "other@example.com")
    theirs = ask(client, other, "Tell me a joke")["conversation_id"]
    conn.execute("DELETE FROM users WHERE id = %s", (me[0],))
    assert count(conn, "conversations") == 1 and count(conn, "messages") == 2
    assert len(stored(conn, theirs)) == 2


def test_an_administrator_and_a_visitor_are_refused(client, conn):
    _, admin = user(conn, "admin@example.com", "administrator")
    for method, path in (("GET", "/advisor/conversations"), ("DELETE", "/advisor/conversations")):
        assert client.request(method, path, headers=admin).status_code == 403
        assert client.request(method, path).status_code == 401


# --- the database rules -------------------------------------------------------------------------


@pytest.fixture
def conversation(conn, me):
    return conn.execute(
        "INSERT INTO conversations (user_id, kind) VALUES (%s, 'advisor') RETURNING id", (me[0],)
    ).fetchone()["id"]


def insert(conn, conversation, author, status=None, refused=False, cited=(), body="Text"):
    conn.execute(
        "INSERT INTO messages (conversation_id, author, body, status, refused, cited_chunk_ids) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (conversation, author, body, status, refused, list(cited)),
    )


@pytest.mark.parametrize(
    "author, status, refused, cited, body",
    [
        ("user", None, False, (), "Q"),
        ("assistant", "answered", False, (5, 7), "A"),
        ("assistant", "off_topic", True, (), "A"),
    ],
)
def test_valid_messages_are_accepted(conn, conversation, author, status, refused, cited, body):
    insert(conn, conversation, author, status, refused, cited, body)


@pytest.mark.parametrize(
    "author, status, refused, cited, body",
    [
        ("system", None, False, (), "Q"),  # unknown author
        ("user", "answered", False, (), "Q"),  # a question has no status
        ("user", None, True, (), "Q"),  # nor a refusal flag
        ("user", None, False, (5,), "Q"),  # nor citations
        ("assistant", None, False, (5,), "A"),  # an answer has a status
        ("assistant", "answered", False, (), "A"),  # an answer cites something
        ("assistant", "answered", True, (5,), "A"),  # answered is not a refusal
        ("assistant", "off_topic", False, (), "A"),  # a refusal reason is a refusal
        ("assistant", "off_topic", True, (5,), "A"),  # a refusal cites nothing
        ("user", None, False, (), ""),  # never empty
    ],
)
def test_invalid_messages_are_rejected(conn, conversation, author, status, refused, cited, body):
    with pytest.raises(errors.CheckViolation), conn.transaction():
        insert(conn, conversation, author, status, refused, cited, body)


def test_only_known_conversation_kinds(conn, me):
    with pytest.raises(errors.CheckViolation), conn.transaction():
        conn.execute("INSERT INTO conversations (user_id, kind) VALUES (%s, 'support')", (me[0],))


# --- the contract -------------------------------------------------------------------------------


def test_history_responses_match_the_openapi_schema(client, me, built, llm):
    spec = app.openapi()

    def schema(path, method):
        content = spec["paths"][path][method]["responses"]["200"]["content"]
        return dict(content["application/json"]["schema"], components=spec["components"])

    answered(llm)
    body = ask(client, me[1], QUESTION)
    jsonschema.validate(body, schema("/advisor/ask", "post"))
    jsonschema.validate(
        client.get("/advisor/conversations", headers=me[1]).json(),
        schema("/advisor/conversations", "get"),
    )
    jsonschema.validate(
        client.get("/advisor/conversations/%d" % body["conversation_id"], headers=me[1]).json(),
        schema("/advisor/conversations/{conversation_id}", "get"),
    )
    ask_body = spec["paths"]["/advisor/ask"]["post"]["requestBody"]["content"]["application/json"]
    assert "conversation_id" in spec["components"]["schemas"]["AskRequest"]["properties"]
    assert ask_body
