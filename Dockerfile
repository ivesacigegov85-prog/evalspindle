ARG NODE_IMAGE=node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202
ARG PYTHON_IMAGE=python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2

FROM ${NODE_IMAGE} AS studio
WORKDIR /build/web
ENV CI=true
RUN npm install -g --ignore-scripts --no-audit --no-fund pnpm@11.25.0
COPY web/package.json web/pnpm-lock.yaml web/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY web/ ./
RUN pnpm build

FROM ${PYTHON_IMAGE} AS package
ENV UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /build
RUN pip install --no-cache-dir --disable-pip-version-check uv==0.14.0
COPY pyproject.toml uv.lock LICENSE README.md ./
RUN uv sync --frozen --no-dev --extra web --extra postgres --no-install-project
COPY evalspindle/ ./evalspindle/
COPY --from=studio /build/evalspindle/static/ ./evalspindle/static/
RUN uv sync --frozen --no-dev --extra web --extra postgres --no-editable

FROM ${PYTHON_IMAGE} AS runtime
LABEL org.opencontainers.image.title="EvalSpindle" org.opencontainers.image.licenses="MIT"
ENV PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    EVALSPINDLE_DB=/data/studio.sqlite3 EVALSPINDLE_ALLOW_MODELS=0
RUN groupadd --gid 10001 studio && useradd --no-create-home --uid 10001 --gid studio studio \
    && mkdir /data && chown studio:studio /data
COPY --from=package /opt/venv /opt/venv
WORKDIR /app
USER 10001:10001
RUN package="$(python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')/evalspindle" \
    && test -f "$package/py.typed" \
    && test -s "$package/static/index.html" \
    && evalspindle --db :memory: run starter --quiet --min-success 1
EXPOSE 8765
HEALTHCHECK --interval=20s --timeout=25s --start-period=180s --retries=6 \
    CMD ["python", "-IS", "-c", "import socket; s=socket.socket(); s.settimeout(10); s.connect(('127.0.0.1',8765)); s.sendall(b'GET /api/health HTTP/1.0\\r\\nHost: localhost\\r\\n\\r\\n'); status=s.makefile('rb').readline(256).split()[1]; s.close(); raise SystemExit(status != b'200')"]
CMD ["python", "-m", "uvicorn", "evalspindle.api.app:from_env", "--factory", "--host", "0.0.0.0", "--port", "8765", "--no-access-log", "--no-proxy-headers"]
