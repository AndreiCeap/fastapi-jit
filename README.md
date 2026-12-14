# fastapi-jit

> **Threat:** a Stripe key in `os.environ` leaks through a crash dump or `/proc`. **Result:** it is never there; 1Claw serves it per request.

**A FastAPI dependency that reads its secret from [1Claw](https://1claw.co) on every request.** The Stripe key is never in `os.environ`, a `.env` file, a log or the response. The endpoint shows only its length and a short fingerprint.

![demo](docs/demo.gif)

## How 1Claw is used

| Feature | File | Endpoint or call |
|---|---|---|
| Just-in-time read: `Depends(vault_secret("fastapi-jit/stripe-key"))` fetches on each request, no secret cache | `app.py` `vault_secret()` | `GET /v1/vaults/:id/secrets/fastapi-jit/stripe-key` (`client.secrets.get`) |
| Agent JWT cached about 1 h and refreshed by the SDK, not per request | `app.py` `client()` | `POST /v1/auth/agent-token` (`create_client(api_key=ocv_...)`) |
| Scoped agent: read on `fastapi-jit/**` only, 5-minute tokens, pinned to one vault | `admin.py setup` | `POST /v1/agents`, `POST /v1/vaults/:id/policies` |
| Deny by default: `/payroll` asks for `hr/payroll-key`, 1Claw answers 403, the app relays 403 | `app.py` | `GET /v1/vaults/:id/secrets/hr/payroll-key` |
| Rotate the secret while the app runs: the next request sees the new value | `admin.py rotate` | `PUT /v1/vaults/:id/secrets/fastapi-jit/stripe-key` |

Upstream 401 and 403 become 403, 404 stays 404, 402 becomes 503 (quota: not retried), anything else becomes 502. Server error text is never passed on.

## Run it

Needs Python 3.12+ and a 1Claw account (the free tier is enough: about 12 API calls for the smoke test).

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env        # fill in ONECLAW_API_KEY (your 1ck_ key) and ONECLAW_VAULT_ID (an existing vault)
.venv/bin/python admin.py setup    # stores two random dummy secrets, creates the agent + policy, writes the agent key to .env
.venv/bin/uvicorn app:app --port 8765
curl localhost:8765/charge         # {"used":"fastapi-jit/stripe-key","length":40,"fingerprint":"...","mask":"********"}
.venv/bin/python admin.py rotate   # new value in 1Claw; curl again: new fingerprint, no restart
curl -i localhost:8765/payroll     # 403: out of the agent's scope
```

The app reads `.env` into a dict, not into `os.environ`, so `/proc/<pid>/environ` of the server has no 1Claw or Stripe variable at all. Only the agent key (`ocv_`) is a secret the app holds; the Stripe key is fetched, used and dropped inside one request. The `ONECLAW_API_KEY` human key is only for `admin.py`: remove it from `.env` when you stop rotating.

## Tests

```bash
.venv/bin/python -m pytest -q                                   # mocked, no network
ONECLAW_SMOKE=1 .venv/bin/python -m pytest tests/test_smoke.py -s   # one live run: read, rotate, 403
```

MIT.
