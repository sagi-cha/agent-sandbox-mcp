#!/usr/bin/env python3
"""Apply agent-sandbox-mcp customizations to a pristine sandbox-env-mcp checkout.

Run at image build time: python3 apply_patches.py <upstream-checkout-dir>
Every replacement asserts its anchor occurs exactly once, so upstream drift
fails the build loudly instead of silently producing a broken image.
"""
from __future__ import annotations

import sys
from pathlib import Path


def rep(root: Path, rel: str, old: str, new: str) -> None:
    path = root / rel
    text = path.read_text()
    found = text.count(old)
    if found != 1:
        raise SystemExit(f"anchor mismatch in {rel}: found {found} (expected 1): {old[:80]!r}")
    path.write_text(text.replace(old, new, 1))
    print(f"patched {rel}")


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()

    # --- 0001: resource limits (config) ---
    rep(
        root,
        "src/sandbox_mcp/config.py",
        '    host: str = ""\n    tls_verify: bool = False\n    cert_path: str = ""\n',
        '    host: str = ""\n    tls_verify: bool = False\n    cert_path: str = ""\n'
        "    # Resource limits per agent container (0 = unlimited / Docker default).\n"
        "    mem_limit: int = 0\n"
        "    mem_swap_limit: int = 0\n"
        "    nano_cpus: int = 0\n"
        "    pids_limit: int = 0\n",
    )
    rep(
        root,
        "src/sandbox_mcp/config.py",
        '        "docker_cert_path": ("docker", "cert_path", str),\n',
        '        "docker_cert_path": ("docker", "cert_path", str),\n'
        '        "docker_mem_limit": ("docker", "mem_limit", int),\n'
        '        "docker_mem_swap_limit": ("docker", "mem_swap_limit", int),\n'
        '        "docker_nano_cpus": ("docker", "nano_cpus", int),\n'
        '        "docker_pids_limit": ("docker", "pids_limit", int),\n',
    )

    # --- 0001: resource limits (docker backend; SDK kwarg is memswap_limit) ---
    rep(
        root,
        "src/sandbox_mcp/backends/docker_backend.py",
        "        if purpose:\n"
        '            labels["sandbox-mcp.purpose"] = purpose\n'
        "\n"
        "        try:\n"
        "            self._ensure_client().containers.run(\n",
        "        if purpose:\n"
        '            labels["sandbox-mcp.purpose"] = purpose\n'
        "\n"
        "        # Resource limits from [docker] (0 = omit = Docker default).\n"
        "        _limits: dict = {}\n"
        "        if docker_cfg.mem_limit:\n"
        '            _limits["mem_limit"] = docker_cfg.mem_limit\n'
        "        if docker_cfg.mem_swap_limit:\n"
        '            _limits["memswap_limit"] = docker_cfg.mem_swap_limit\n'
        "        if docker_cfg.nano_cpus:\n"
        '            _limits["nano_cpus"] = docker_cfg.nano_cpus\n'
        "        if docker_cfg.pids_limit:\n"
        '            _limits["pids_limit"] = docker_cfg.pids_limit\n'
        "\n"
        "        try:\n"
        "            self._ensure_client().containers.run(\n",
    )
    rep(
        root,
        "src/sandbox_mcp/backends/docker_backend.py",
        "                labels=labels,\n"
        "            )\n"
        "        except _docker_module().errors.ImageNotFound:\n",
        "                labels=labels,\n"
        "                **_limits,\n"
        "            )\n"
        "        except _docker_module().errors.ImageNotFound:\n",
    )

    # --- 0002: shell auto-heal (registry) ---
    rep(
        root,
        "src/sandbox_mcp/shell_registry.py",
        "    def get_or_create_default(self, machine: str, factory: Callable[[], ShellSession]) -> str:\n"
        "        existing = self._default_shells.get(machine)\n"
        "        if existing and existing in self._shells:\n"
        "            return existing\n",
        "    def get_or_create_default(self, machine: str, factory: Callable[[], ShellSession]) -> str:\n"
        "        existing = self._default_shells.get(machine)\n"
        "        if existing and existing in self._shells:\n"
        '            if self._shells[existing]["session"].state != "terminated":\n'
        "                return existing\n"
        "            # auto-heal: close the corpse and fall through to recreate\n"
        "            self.close(existing)\n",
    )
    rep(
        root,
        "src/sandbox_mcp/shell_registry.py",
        "    def count_shells(self, machine: str | None = None) -> int:\n",
        "    def sweep_terminated(self, max_age_s: float = 60.0) -> int:\n"
        '        """Close terminated shells terminated more than max_age_s ago."""\n'
        "        import time as _time\n"
        "\n"
        "        now = _time.time()\n"
        "        closed = 0\n"
        "        for sid, entry in list(self._shells.items()):\n"
        '            sess = entry["session"]\n'
        '            if sess.state != "terminated":\n'
        "                continue\n"
        '            term_at = getattr(sess, "terminated_at", None) or sess._started_at\n'
        "            if now - term_at < max_age_s:\n"
        "                continue\n"
        "            if self.close(sid):\n"
        "                closed += 1\n"
        "        return closed\n"
        "\n"
        "    def count_shells(self, machine: str | None = None) -> int:\n",
    )

    # --- 0002: track termination time (shell session) ---
    rep(
        root,
        "src/sandbox_mcp/shell_session.py",
        '        self.exit_reason = "unknown"\n        self.last_exit_code = None\n',
        '        self.exit_reason = "unknown"\n        self.terminated_at = None\n        self.last_exit_code = None\n',
    )
    rep(
        root,
        "src/sandbox_mcp/shell_session.py",
        '        self._state = "terminated"\n        self._prompt_event.set()\n',
        '        self._state = "terminated"\n        self.terminated_at = time.time()\n        self._prompt_event.set()\n',
    )
    rep(
        root,
        "src/sandbox_mcp/shell_session.py",
        '            self._state = "terminated"\n            self._prompt_event.set()\n',
        '            self._state = "terminated"\n            self.terminated_at = time.time()\n            self._prompt_event.set()\n',
    )

    # --- 0002: heal explicit shells + busy fallback (server) ---
    rep(
        root,
        "src/sandbox_mcp/server.py",
        "    def _handle_shell_exec(self, args):\n"
        '        timeout = args.get("timeout", 10)\n',
        "    def _handle_shell_exec(self, args):\n"
        "        # auto-heal: sweep corpses opportunistically on every exec\n"
        "        self.shells.sweep_terminated(60.0)\n"
        '        timeout = args.get("timeout", 10)\n',
    )
    rep(
        root,
        "src/sandbox_mcp/server.py",
        "        if shell_id:\n"
        "            session = self.shells.get(shell_id)\n"
        "            if session is None:\n"
        '                return {"error": f"Unknown shell_id: {shell_id}"}\n',
        "        if shell_id:\n"
        "            session = self.shells.get(shell_id)\n"
        "            if session is None:\n"
        '                return {"error": f"Unknown shell_id: {shell_id}"}\n'
        "            machine = self.shells.get_machine(shell_id)\n"
        '            if session.state == "terminated" and machine is not None:\n'
        "                # auto-heal explicit shell: respawn and run here\n"
        "                was_default = self.shells._default_shells.get(machine) == shell_id\n"
        "                self.shells.close(shell_id)\n"
        "                backend = self.machines.get_backend(machine)\n"
        "                session = backend.open_shell(machine)\n"
        '                shell_id = self.shells.open(machine, session, purpose="healed")\n'
        "                if was_default:\n"
        "                    self.shells.set_default(shell_id)\n",
    )
    rep(
        root,
        "src/sandbox_mcp/server.py",
        '        result = session.send(args["command"], wait=wait, timeout=timeout, max_output=max_output)\n',
        '        result = session.send(args["command"], wait=wait, timeout=timeout, max_output=max_output)\n'
        "        # auto-heal: target shell busy (another agent's command running) ->\n"
        "        # run via one-off exec instead of colliding with shared cd/env.\n"
        "        if (\n"
        '            result.get("status") == "error"\n'
        '            and "shell waiting" in result.get("error", "").lower()\n'
        "            and not args.get(\"shell_id\")\n"
        "        ):\n"
        "            try:\n"
        "                backend = self.machines.get_backend(machine)\n"
        '                oo = backend.exec_oneoff(machine, args["command"], timeout=max(timeout, 30))\n'
        '                if oo.get("error_kind") is None and oo.get("exit_code") != -1:\n'
        "                    out = oo.get(\"output\", \"\")\n"
        '                    if oo.get("stderr"):\n'
        '                        out = (out + oo["stderr"]).strip()\n'
        "                    return {\n"
        '                        "output": out,\n'
        '                        "exit_code": oo.get("exit_code"),\n'
        '                        "status": "ready",\n'
        '                        "via": "exec_oneoff",\n'
        '                        "shell_id": shell_id,\n'
        "                    }\n"
        "            except Exception:\n"
        "                pass\n",
    )

    print("all patches applied")


if __name__ == "__main__":
    main()
