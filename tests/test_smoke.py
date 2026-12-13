"""Opt-in live check: ONECLAW_SMOKE=1 .venv/bin/python -m pytest tests/test_smoke.py -s
About 12 1Claw API calls (needs .env after `python admin.py setup`). Never prints secret values."""
import os

import pytest
from fastapi.testclient import TestClient

import admin
import app as appmod

pytestmark = pytest.mark.skipif(os.environ.get("ONECLAW_SMOKE") != "1", reason="set ONECLAW_SMOKE=1 to run against the live API")


def test_live_jit_read_rotation_and_403():
    t = TestClient(appmod.app)
    first = t.get("/charge")
    assert first.status_code == 200, first.text
    assert t.get("/charge").json()["fingerprint"] == first.json()["fingerprint"]
    c, vault, _ = admin.human(appmod.ENV)
    admin.rotate(c, vault, log=lambda *_: None)
    after = t.get("/charge").json()  # same process, no restart
    assert after["fingerprint"] != first.json()["fingerprint"]
    denied = t.get("/payroll")
    assert denied.status_code == 403, denied.text
    assert not any(k.startswith("STRIPE") for k in os.environ)
    print(f"OK: JIT read ({after['length']} chars), rotation picked up with no restart, /payroll -> 403")
