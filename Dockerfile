FROM node:24.22.3-bookworm-slim@sha256:0e2646ab57e77b7a384a0cb59b6815b182c77e1f9c3ba36bd8435bd9c4e6680e AS frontend
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/src ./src
COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
RUN npm run build

FROM python:3.14.8-slim-trixie@sha256:9b629e83e1a517e01eaf7a36362563c0c7f620d3e4747f7dcf79564e290b7b48 AS dependencies
WORKDIR /build/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN python -m venv /tools \
    && /tools/bin/pip install --no-cache-dir uv==0.13.9 \
    && /tools/bin/uv export --locked --no-dev --no-emit-project --format requirements-txt > /build/requirements.txt \
    && python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --require-hashes --only-binary=:all: -r /build/requirements.txt \
    && /opt/venv/bin/pip check
ENV TIKTOKEN_CACHE_DIR=/opt/tokenizer
RUN /opt/venv/bin/python -c "import tiktoken; assert tiktoken.get_encoding('cl100k_base').encode('ready')"

FROM python:3.14.8-slim-trixie@sha256:9b629e83e1a517e01eaf7a36362563c0c7f620d3e4747f7dcf79564e290b7b48
ENV PATH=/opt/venv/bin:$PATH \
    TIKTOKEN_CACHE_DIR=/opt/tokenizer \
    HOME=/tmp TMPDIR=/tmp \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
WORKDIR /app
COPY --from=dependencies /opt/venv /opt/venv
COPY --from=dependencies /opt/tokenizer /opt/tokenizer
COPY backend/src/bedrock_chat ./bedrock_chat
COPY backend/gunicorn.conf.py ./gunicorn.conf.py
COPY --from=frontend /build/frontend/dist ./bedrock_chat/static
COPY documents ./documents
COPY backend/scripts/check-corpus.py /tmp/check-corpus.py
RUN python /tmp/check-corpus.py /app
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "gunicorn", "--config", "/app/gunicorn.conf.py", "bedrock_chat.app:create_app()"]
