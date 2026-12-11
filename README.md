# agent-sandbox-mcp

Patched build of upstream [`hs3434/sandbox-env-mcp`](https://github.com/hs3434/sandbox-env-mcp), published as public GHCR images so you never build locally.

> **Modified version notice (AGPL §5a/§5b, §13):** This is a modified
> work based on sandbox-env-mcp (Copyright (C) 2024 Sandbox MCP
> Contributors), released under the GNU Affero General Public License
> v3 or any later version. Corresponding Source for the exact image
> build is this repository (`scripts/apply_patches.py` + pinned
> `UPSTREAM_SHA` reproduces the modified source). Users interacting
> remotely can obtain it from this repository at no charge.

## Images

| Image | Purpose |
|---|---|
| `ghcr.io/sagi-cha/agent-sandbox-mcp:latest` | MCP server (HTTP on 8010) |
| `ghcr.io/sagi-cha/agent-sandbox:latest` | Agent container image (git/gh/node/python/uv/ripgrep/...) |

Both multi-arch (`linux/amd64`, `linux/arm64`), built by CI on every push to `main`.

## What differs from upstream

Customizations are applied at image build time by `scripts/apply_patches.py` (exact-anchor replacements, fail-loud on drift), pinned to an upstream commit in `UPSTREAM_SHA`:

1. **Resource limits** — `DockerConfig` gains `mem_limit`, `mem_swap_limit`, `nano_cpus`, `pids_limit`; flat keys under `[docker]` in `config.toml`. Docker-py kwarg is `memswap_limit` (no underscore).
2. **Shell auto-heal**:
   - Terminated default shell is closed and recreated transparently on next `shell_exec` — agents never waste a turn on `shell_remove + shell_new`. Explicit terminated shells are likewise respawned.
   - If the default shell is busy (`waiting`, another agent's command running), the command runs via a one-off exec (`backend.exec_oneoff`) instead of colliding — no shared `cd`/env leakage.
   - Sweeper closes terminated shells older than 60s so the registry doesn't accumulate corpses.

If patching fails (upstream drift), the CI build fails loudly. Bump `UPSTREAM_SHA`, fix the anchors in `scripts/apply_patches.py`, done.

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

GNU Affero General Public License v3 or later (see `LICENSE`).
Upstream: Copyright (C) 2024 Sandbox MCP Contributors, AGPL-3.0-or-later.
This repository carries the AGPL license text and build/patch scripts only.
