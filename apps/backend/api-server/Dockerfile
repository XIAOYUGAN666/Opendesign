FROM ghcr.io/astral-sh/uv:0.12.10 AS uv

FROM python:3.12.10-slim-bookworm AS base
COPY --from=uv /uv /uvx /usr/local/bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy

FROM base AS dependencies
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --no-dev

FROM dependencies AS development
COPY . ./
RUN uv sync --locked --no-install-project
CMD ["uv", "run", "--frozen", "uvicorn", "src.interfaces.main:app", "--host", "127.0.0.1", "--port", "8124"]

FROM dependencies AS production
COPY src ./src
CMD ["/app/.venv/bin/uvicorn", "src.interfaces.main:app", "--host", "127.0.0.1", "--port", "8124"]

FROM dependencies AS migration
COPY alembic.ini ./
COPY migrations ./migrations
COPY src ./src
CMD ["/app/.venv/bin/alembic", "upgrade", "head"]
