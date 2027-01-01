"""The real Pathly API for the end-to-end tests (DIP-71), with three things replaced.

- The database: a schema of its own (`pathly_e2e`), dropped and built again at every start from the
  migrations and the synthetic edge cases of DIP-57. Other schemas are not touched.
- The day: `evaluationDay` of that dataset, so records do not expire and results do not change.
- The language model: a script that answers by keywords. Everything around it is the real code:
  redaction, validation, retrieval, the citation check and the refusals.

Playwright starts it (see src/frontend/playwright.config.ts): python tests/e2e/server.py
"""

import json
import os
import re
import secrets
import sys
from datetime import date
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "evaluation" / "datasets" / "edge-cases.json"
SCHEMA = "pathly_e2e"
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")

sys.path.insert(0, str(ROOT / "tests" / "backend"))


def database_url() -> str:
    """E2E_DATABASE_URL pointed at the test schema; only a database on this computer."""
    url = os.environ.get("E2E_DATABASE_URL")
    if not url:
        raise SystemExit("Set E2E_DATABASE_URL, see tests/e2e/README.md")
    if conninfo_to_dict(url).get("host") not in LOCAL_HOSTS:
        raise SystemExit("E2E_DATABASE_URL must name a database on localhost")
    return make_conninfo(url, options="-c search_path=%s" % SCHEMA)


def prepare(url: str, data: dict, today: date) -> None:
    from app.jobs import seed_edge_cases
    from app.services import knowledge
    from helpers import migrate_up

    with psycopg.connect(url, row_factory=dict_row) as conn:
        conn.execute("DROP SCHEMA IF EXISTS %s CASCADE" % SCHEMA)
        conn.execute("CREATE SCHEMA %s" % SCHEMA)
        migrate_up(conn)
        seed_edge_cases.load(conn, data)
        knowledge.sync(conn, today)


# --- the scripted language model ------------------------------------------------------------------


def onboarding_reply(text: str) -> str:
    """The profile fields a model would read from the sentences scenario S1 uses."""
    text = text.lower()
    found = {}
    if "bachelor" in text:
        found.update(current_degree="bachelor", gpa={"value": 3.4, "scale": 4})
    if "master in data science" in text:
        found.update(target_level="master", field="Data Science", target_countries=["Canada"])
    if "ielts 6.5" in text:
        found["language_tests"] = [
            {"test": "ielts", "score": 6.5, "planned": False, "sections": None}
        ]
    if "fall 2027" in text:
        found["intake"] = "Fall 2027"
    return json.dumps(found)


def advisor_reply(message: str) -> str:
    """Quote the passage about the test the question names, or say that none answers it."""
    question = message.split("Passages:", 1)[0].lower()
    for chunk_id, passage in re.findall(r"^\[C(\d+)\] (.+)$", message, re.MULTILINE):
        if "ielts" in question and "ielts at least" in passage.lower():
            sentences = re.split(r"(?<=[.!?])\s+", passage.strip())
            return " ".join("%s [C%s]." % (s.rstrip("."), chunk_id) for s in sentences if s)
    return "NO_ANSWER"


def scripted_client():
    from app.llm import LLMClient
    from app.llm.client import MemoryRecorder, ModelConfig
    from app.llm.fake import FakeProvider

    def reply(request) -> str:
        text = request.messages[0].content
        return advisor_reply(text) if request.purpose == "advisor" else onboarding_reply(text)

    # A new provider for each request: it answers once or twice, always from the same script.
    return LLMClient(
        FakeProvider([reply, reply], default=None),
        ModelConfig("scripted", "dip-71", 4000),
        MemoryRecorder(),
    )


def main() -> None:
    url = database_url()
    os.environ.update(
        DATABASE_URL=url,
        JWT_SECRET=secrets.token_urlsafe(48),
        RATE_LIMIT_AUTH_PER_MINUTE="0",
        RATE_LIMIT_ADVISOR_PER_MINUTE="0",
    )
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    today = date.fromisoformat(data["evaluationDay"])
    prepare(url, data, today)

    import uvicorn

    from app.dependencies import get_today
    from app.main import app
    from app.routers import advisor, onboarding

    app.dependency_overrides[get_today] = lambda: today
    app.dependency_overrides[onboarding.llm_client] = scripted_client
    app.dependency_overrides[advisor.llm_client] = scripted_client
    uvicorn.run(
        app, host="127.0.0.1", port=int(os.environ.get("E2E_API_PORT", "8177")), log_level="warning"
    )


if __name__ == "__main__":
    main()
