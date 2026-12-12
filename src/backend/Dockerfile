# dbmate applies the SQL migrations at start-up when RUN_MIGRATIONS=1 (hosted deploys: Render).
# Same major version as the migrate service in docker-compose.yml.
FROM ghcr.io/amacneil/dbmate:2 AS dbmate

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /srv

COPY --from=dbmate /usr/local/bin/dbmate /usr/local/bin/dbmate
COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir .
COPY db/migrations ./db/migrations
COPY start.sh ./

# Run as an unprivileged user.
RUN useradd --system --no-create-home pathly
USER pathly

EXPOSE 8000
CMD ["sh", "./start.sh"]
