# KinGuard API, for Deployxa (#29) or any container host.
#   docker build -t kinguard-api backend && docker run -p 8000:8000 --env-file backend/.env kinguard-api
# Settings come from KINGUARD_* environment variables (see .env.example); none is baked in.

FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY app ./app

FROM python:3.12-slim
RUN useradd --create-home --uid 10001 kinguard
WORKDIR /app
COPY --from=build /app /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PORT=8000 \
    # The host's proxy is the only way in, so its X-Forwarded-For is trusted: without it
    # every client would share the proxy's IP and one IP rate limit would block everyone.
    FORWARDED_ALLOW_IPS="*"
USER kinguard
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=4)"
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --no-server-header"]
