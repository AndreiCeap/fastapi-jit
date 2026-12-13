"""Human-key admin: `python admin.py setup` (one-time) and `python admin.py rotate`.

Needs ONECLAW_API_KEY (1ck_) and ONECLAW_VAULT_ID in .env. The secret values are random dummies built here,
stored in 1Claw and never printed.
"""
from __future__ import annotations

import re
import secrets
import sys
from pathlib import Path
from typing import Any

from oneclaw import create_client

from app import ENV, read_env

STRIPE_PATH, OTHER_PATH = "fastapi-jit/stripe-key", "hr/payroll-key"


def fake_key() -> str:
    return "sk_" + "test_" + secrets.token_urlsafe(24)  # split so no scanner mistakes the source for a key


def ok(what: str, r: Any) -> Any:
    if r.error:
        hint = " Quota or payment required: not retrying." if r.meta.status == 402 else ""
        raise SystemExit(f"1Claw: could not {what} ({r.meta.status}): {r.error.detail or r.error.message}.{hint}")
    return r.data


def items(data: Any, key: str) -> list:
    return data if isinstance(data, list) else data.get(key, [])


def human(env: Path) -> tuple[Any, str, dict[str, str]]:
    cfg = read_env(env)
    if not cfg.get("ONECLAW_API_KEY") or not cfg.get("ONECLAW_VAULT_ID"):
        raise SystemExit("Set ONECLAW_API_KEY (1ck_) and ONECLAW_VAULT_ID in .env first.")
    return create_client(api_key=cfg["ONECLAW_API_KEY"], base_url=cfg.get("ONECLAW_BASE_URL") or "https://api.1claw.co"), cfg["ONECLAW_VAULT_ID"], cfg


def setup(c: Any, vault: str, cfg: dict[str, str], env: Path = ENV, log=print) -> None:
    if cfg.get("ONECLAW_AGENT_API_KEY"):
        raise SystemExit(f"{env} already has ONECLAW_AGENT_API_KEY. Setup already ran; remove it to start over.")
    for path in (STRIPE_PATH, OTHER_PATH):
        ok(f"store {path}", c.secrets.set(vault, path, fake_key(), type="api_key"))
        log(f"secret   {path} stored (random dummy, not shown)")
    created = ok("create agent", c.agents.create(name="fastapi-jit", description="FastAPI JIT secrets demo",
                                                 token_ttl_seconds=300, vault_ids=[vault]))
    agent_id, agent_key = created["agent"]["id"], created["api_key"]
    ok("grant", c.policies.create(vault, principal_type="agent", principal_id=agent_id,
                                  secret_path_pattern="fastapi-jit/**", permissions=["read"]))
    # The API also binds a new agent to the default vault with a read+write policy: undo that.
    ok("pin vault", c.agents.update(agent_id, vault_ids=[vault]))
    for v in items(ok("list vaults", c.vaults.list()), "vaults"):
        if v["id"] != vault:
            for p in items(ok("list policies", c.policies.list(v["id"])), "policies"):
                if p.get("principal_id") == agent_id:
                    ok("delete stray policy", c.policies.delete(v["id"], p["id"]))
    log(f"agent    {agent_id}: read on fastapi-jit/** only, 5-minute tokens, pinned to the vault")
    env.touch(mode=0o600, exist_ok=True)
    env.chmod(0o600)  # restrict before the key is written
    text = re.sub(r"^ONECLAW_AGENT_API_KEY=.*\n?", "", env.read_text(), flags=re.M)
    env.write_text(f"{text}{'' if text.endswith(chr(10)) else chr(10)}ONECLAW_AGENT_API_KEY={agent_key}\n")
    log("saved    agent key -> .env (mode 600, not printed)")


def rotate(c: Any, vault: str, log=print) -> None:
    d = ok("rotate", c.secrets.set(vault, STRIPE_PATH, fake_key(), type="api_key"))
    log(f"rotated  {STRIPE_PATH} -> version {d.get('version', '?')} (new random dummy, not shown)")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd not in ("setup", "rotate"):
        sys.exit(__doc__)
    c, vault, cfg = human(ENV)
    setup(c, vault, cfg) if cmd == "setup" else rotate(c, vault)
