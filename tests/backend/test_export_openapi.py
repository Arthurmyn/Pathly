"""The OpenAPI schema the frontend's typed client is generated from (DIP-58) matches the API."""

import json

from app.jobs import export_openapi
from app.main import app


def test_the_frontend_schema_is_up_to_date():
    """Fails when an endpoint changed without regenerating the client: run
    `python -m app.jobs.export_openapi` (src/backend), then `npm run api:types` (src/frontend)."""
    committed = export_openapi.DEFAULT_OUT.read_text(encoding="utf-8")
    assert committed == export_openapi.render()
    assert json.loads(committed)["paths"].keys() == app.openapi()["paths"].keys()


def test_the_generated_types_cover_every_path():
    types = (export_openapi.DEFAULT_OUT.parent / "schema.ts").read_text(encoding="utf-8")
    missing = [p for p in app.openapi()["paths"] if '"%s": {' % p not in types]
    assert missing == [], "run npm run api:types in src/frontend"


def test_check_mode_reports_an_out_of_date_file(tmp_path, capsys):
    out = tmp_path / "openapi.json"
    out.write_text("{}\n", encoding="utf-8")
    assert export_openapi.main(["--out", str(out), "--check"]) == 1
    assert "out of date" in capsys.readouterr().err
    assert export_openapi.main(["--out", str(out)]) == 0
    assert export_openapi.main(["--out", str(out), "--check"]) == 0
