# Performance measurements (DIP-73)

They check NFR-06: pages within 2 seconds, advisor answers within 10 seconds (95th percentile). Results and deviations: [docs/evaluation.md, section 9.7](../../docs/evaluation.md#97-performance-nfr-06). They are run by hand, not in CI, where timings vary too much.

## Pages
Needs Google Chrome and `npm ci` in `src/frontend`.
```
cd src/frontend
PERF_SITE=https://stepup.website PERF_API=https://api.stepup.website npm run perf:pages
```
It registers a temporary account with an invented profile on that site and deletes it at the end. If the script is killed, the account (`perf-<time>@example.com`) stays and has to be deleted by hand. A full run takes about 5 minutes. The exit code is 1 when a page is over the limit or does not load.

| Variable | Default | Meaning |
|---|---|---|
| `PERF_SITE`, `PERF_API` | localhost:3000, localhost:8000 | The website and its API |
| `PERF_RUNS` | 20 | Loads per page |
| `PERF_ONLY` | all pages | Comma-separated paths to measure |
| `PERF_LATENCY_MS` | 0 | Delay added to every request, to imitate a network |
| `PERF_OUT`, `PERF_COMMIT` | none | Result file, and the measured version written into it |

## API and SQL
Needs Python with the backend installed and PostgreSQL 16 on this computer. The schema `pathly_perf` is dropped and built again at every start.
```
docker run -d --name pathly-perf-db -e POSTGRES_PASSWORD=perf-only -e POSTGRES_DB=pathly_perf -p 127.0.0.1:55433:5432 postgres:16
PERF_DATABASE_URL=postgresql://postgres:perf-only@localhost:55433/pathly_perf python tests/performance/queries.py
```
`--copies 49` measures with 1000 programmes, `--out FILE` saves the result. The language model is replaced by an instant reply, so the advisor's figure is Pathly's own share of the time.
