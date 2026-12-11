# syntax=docker/dockerfile:1
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends openssh-client git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ARG UPSTREAM_SHA=939e52cae4a392b9e5ade9db217b70c91152deb9
ARG PIP_EXTRA_ARGS=""

WORKDIR /src
RUN git init -q . && git remote add origin https://github.com/hs3434/sandbox-env-mcp.git && git fetch --depth 1 origin "${UPSTREAM_SHA}" && git checkout FETCH_HEAD

COPY scripts/apply_patches.py /apply_patches.py
RUN python3 /apply_patches.py /src && python3 -m py_compile src/sandbox_mcp/config.py src/sandbox_mcp/backends/docker_backend.py src/sandbox_mcp/shell_registry.py src/sandbox_mcp/shell_session.py src/sandbox_mcp/server.py

WORKDIR /app
COPY --from=0 /src/pyproject.toml /src/LICENSE ./
COPY --from=0 /src/src/ ./src/
RUN pip install --no-cache-dir ${PIP_EXTRA_ARGS} .

ENV HOME=/home/sandbox
RUN mkdir -p /home/sandbox/.sandbox-mcp

ENTRYPOINT ["sandbox-mcp-http"]
