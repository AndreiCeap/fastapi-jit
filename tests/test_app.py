"""No network: 1Claw is an httpx MockTransport."""
import httpx
import pytest
from fastapi.testclient import TestClient
from oneclaw import create_client

import admin
import app as appmod

VALUE = "sk_" + "test_" + "Z" * 30  # fake, split so no scanner matches the source
PATH = "fastapi-jit/stripe-key"


def fake_1claw(seen, status=None, value=VALUE):
    def handle(req: httpx.Request) -> httpx.Response:
        seen.append(f"{req.method} {req.url.path}")
        if req.url.path == "/v1/auth/agent-token":
            return httpx.Response(200, json={"access_token": "jwt", "expires_in": 3600, "agent_id": "a1"})
        if status:
            return httpx.Response(status, json={"detail": "SENSITIVE server text"})
        if req.url.path.endswith(PATH.replace("/", "%2F")) or req.url.path.endswith(PATH):
            return httpx.Response(200, json={"path": PATH, "value": value})
        return httpx.Response(403, json={"detail": "no policy"})
    return handle


@pytest.fixture
def web(monkeypatch):
    def make(status=None):
        seen = []
        c = create_client(api_key="ocv" + "_test", base_url="https://api.test")
        c._http._client = httpx.Client(base_url="https://api.test", transport=httpx.MockTransport(fake_1claw(seen, status)))
        c.vault_id = "v1"
        monkeypatch.setattr(appmod, "client", lambda: c)
        return TestClient(appmod.app), seen
    return make


def test_value_never_in_response_and_fetched_per_request(web, monkeypatch):
    t, seen = web()
    r1, r2 = t.get("/charge"), t.get("/charge")
    assert r1.status_code == 200 and VALUE not in r1.text
    assert r1.json()["length"] == len(VALUE) and len(r1.json()["fingerprint"]) == 8
    assert seen.count("POST /v1/auth/agent-token") == 1  # JWT cached
    assert sum(s.startswith("GET /v1/vaults/v1/secrets/") for s in seen) == 2  # secret re-read each time
    import os
    assert not any(VALUE in v for v in os.environ.values())


@pytest.mark.parametrize("upstream,ours", [(403, 403), (401, 403), (404, 404), (500, 502), (402, 503)])
def test_status_mapping_hides_server_text(web, upstream, ours):
    r = web(upstream)[0].get("/charge")
    assert r.status_code == ours and "SENSITIVE" not in r.text


def test_out_of_scope_path_is_403(web):
    r = web()[0].get("/payroll")
    assert r.status_code == 403 and "hr/payroll-key" in r.json()["detail"]


def test_read_env_not_exported(tmp_path):
    f = tmp_path / ".env"
    f.write_text("# c\nONECLAW_VAULT_ID=abc\nX=\n")
    assert appmod.read_env(f) == {"ONECLAW_VAULT_ID": "abc", "X": ""}


def test_fake_key_is_random_and_stripe_shaped():
    a, b = admin.fake_key(), admin.fake_key()
    assert a != b and a.startswith("sk_" + "test_") and len(a) > 30


def test_setup_refuses_second_run_and_writes_key_without_printing(tmp_path):
    env = tmp_path / ".env"
    env.write_text("ONECLAW_API_KEY=h\nONECLAW_VAULT_ID=v1\n")
    log = []

    class R:  # minimal OneclawResponse stand-in
        def __init__(self, data): self.data, self.error = data, None

    class C:
        secrets = type("S", (), {"set": staticmethod(lambda *a, **k: R({}))})
        agents = type("A", (), {"create": staticmethod(lambda *a, **k: R({"agent": {"id": "a1"}, "api_key": "ocv" + "_fake"})),
                                "update": staticmethod(lambda *a, **k: R({}))})
        policies = type("P", (), {"create": staticmethod(lambda *a, **k: R({})),
                                  "list": staticmethod(lambda v: R({"policies": [{"id": "p1", "principal_id": "a1"}]})),
                                  "delete": staticmethod(lambda v, p: log.append(f"deleted {v}/{p}") or R({}))})
        vaults = type("V", (), {"list": staticmethod(lambda: R({"vaults": [{"id": "v1"}, {"id": "default"}]}))})

    out = []
    admin.setup(C, "v1", admin.read_env(env), env=env, log=out.append)
    assert log == ["deleted default/p1"]  # stray default-vault policy removed, pinned vault untouched
    assert "ocv" + "_fake" in env.read_text() and not any("ocv" in line for line in out)
    assert oct(env.stat().st_mode)[-3:] == "600"
    with pytest.raises(SystemExit, match="already ran"):
        admin.setup(C, "v1", admin.read_env(env), env=env, log=out.append)
