"""FastAPI app whose Stripe key lives only in 1Claw: fetched per request, never in os.environ."""
from __future__ import annotations

import hashlib
import os
from functools import lru_cache
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from oneclaw import OneclawError, create_client

ENV = Path(__file__).resolve().parent / ".env"


def read_env(path: Path = ENV) -> dict[str, str]:
    """Read .env into a dict. It is deliberately not copied into os.environ."""
    pairs = (line.partition("=") for line in path.read_text().splitlines()) if path.exists() else ()
    return {k.strip(): v.strip() for k, sep, v in pairs if sep and not k.lstrip().startswith("#")}


@lru_cache
def client():
    """One client for the process: it keeps the agent JWT (about 1 h) and refreshes it before it expires."""
    cfg = {**read_env(), **{k: v for k, v in os.environ.items() if k.startswith("ONECLAW_")}}
    if not cfg.get("ONECLAW_AGENT_API_KEY") or not cfg.get("ONECLAW_VAULT_ID"):
        raise HTTPException(500, "Set ONECLAW_AGENT_API_KEY and ONECLAW_VAULT_ID (see .env.example).")
    c = create_client(api_key=cfg["ONECLAW_AGENT_API_KEY"], base_url=cfg.get("ONECLAW_BASE_URL") or "https://api.1claw.co")
    c.vault_id = cfg["ONECLAW_VAULT_ID"]
    return c


def vault_secret(path: str):
    """FastAPI dependency: reads `path` from the vault on every request. The value is never cached."""
    def dependency() -> str:
        c = client()
        try:
            r = c.secrets.get(c.vault_id, path)
        except OneclawError as e:  # token exchange failed (bad or revoked agent key)
            raise HTTPException(502, f"1Claw refused the agent key (HTTP {e.status})") from None
        if r.error:
            status = r.meta.status
            if status == 402:  # quota or payment: never retry
                raise HTTPException(503, "1Claw quota or payment required (402); not retrying")
            if status in (401, 403):
                raise HTTPException(403, f"1Claw denied this agent read access to {path}")
            raise HTTPException(404 if status == 404 else 502, f"1Claw could not read {path} (HTTP {status})")
        return r.data["value"]
    return dependency


def describe(value: str) -> dict:
    """What the API may show about a secret: never the value."""
    return {"length": len(value), "fingerprint": hashlib.sha256(value.encode()).hexdigest()[:8], "mask": "*" * 8}


app = FastAPI(title="fastapi-jit")


@app.get("/charge")
def charge(stripe_key: str = Depends(vault_secret("fastapi-jit/stripe-key"))):
    # A real handler would call Stripe with stripe_key here; the demo only describes it.
    return {"used": "fastapi-jit/stripe-key", **describe(stripe_key)}


@app.get("/payroll")
def payroll(key: str = Depends(vault_secret("hr/payroll-key"))):
    return describe(key)  # out of the agent's scope: the dependency answers 403 first
