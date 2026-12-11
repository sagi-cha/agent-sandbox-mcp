# agent-sandbox-mcp

Patched build of upstream [`hs3434/sandbox-env-mcp`](https://github.com/hs3434/sandbox-env-mcp), published as public GHCR images so you never build locally.

## Images

| Image | Purpose |
|---|---|
| `ghcr.io/sagi-cha/agent-sandbox-mcp:latest` | MCP server (HTTP on 8010) |
| `ghcr.io/sagi-cha/agent-sandbox:latest` | Agent container image (git/gh/node/python/uv/ripgrep/...) |

Both multi-arch (`linux/amd64`, `linux/arm64`), built by CI on every push to `main`.

## What differs from upstream

Two patches applied at image build time, pinned to an upstream commit in `UPSTREAM_SHA`:

1. **Resource limits** (`patches/0001-resource-limits.patch`) — `DockerConfig` gains `mem_limit`, `mem_swap_limit`, `nano_cpus`, `pids_limit`; flat keys under `[docker]` in `config.toml`. Docker-py kwarg is `memswap_limit` (no underscore).
2. **Shell auto-heal** (`patches/0002-shell-autoheal.patch`):
   - Terminated default shell is closed and recreated transparently on next `shell_exec` — agents never waste a turn on `shell_remove + shell_new`.
   - If the default shell is busy (`waiting`, another agent's command running), the command runs via a one-off exec (`backend.exec_oneoff`) instead of colliding — no shared `cd`/env leakage. Falls back to a fresh ephemeral shell if one-off exec is unavailable.
   - Background sweeper closes terminated shells older than 60s so the registry doesn't accumulate corpses.

If a patch fails to apply (upstream drift), the CI build fails loudly. Bump `UPSTREAM_SHA`, fix the patch anchors, done.

## Quick start

```bash
mkdir -p config home
openssl rand -base64 48 > config/auth_tokens && chmod 600 config/auth_tokens
# copy config.example.toml -> config/config.toml and set work_home to the absolute host path of ./home
# copy docker-compose.example.yml -> docker-compose.yml, adjust paths/networks
docker compose pull
docker compose up -d
```

Register in your MCP host:

- URL: `http://sandbox-mcp:8010/mcp` (service DNS name on a shared docker network)
- Header: `Authorization: Bearer <contents of config/auth_tokens>`

> ⚠️ The server container mounts `docker.sock` = host root-equivalent. Keep the published port loopback-only (`127.0.0.1:8010:8010`), never expose via a public reverse proxy.

## Updating

`docker compose pull && docker compose up -d` — CI rebuilds on every push here.

## License

Upstream is AGPL-3.0. This repo only carries patches/build config.