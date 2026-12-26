"""Write the API's OpenAPI schema to the frontend, where the typed client is generated from it.

    python -m app.jobs.export_openapi            # writes src/frontend/lib/api/openapi.json
    python -m app.jobs.export_openapi --check    # exit 1 if the file is out of date

The schema is the API contract (DIP-58): `npm run api:types` in src/frontend turns it into
TypeScript types (`lib/api/schema.ts`), so a change of an endpoint shows up as a type error in the
frontend. Neither the database nor the secrets are needed.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

REPO = Path(__file__).resolve().parents[4]
DEFAULT_OUT = REPO / "src" / "frontend" / "lib" / "api" / "openapi.json"


def render() -> str:
    """The schema as stable, sorted JSON text."""
    from app.main import app  # imported here so `--help` works without the app's settings

    return json.dumps(app.openapi(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true", help="only compare, do not write")
    args = parser.parse_args(argv)
    text = render()
    if args.check:
        current = args.out.read_text(encoding="utf-8") if args.out.exists() else ""
        if current != text:
            print(
                "%s is out of date: run python -m app.jobs.export_openapi, then npm run api:types"
                % args.out,
                file=sys.stderr,
            )
            return 1
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print("Wrote %s" % args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
