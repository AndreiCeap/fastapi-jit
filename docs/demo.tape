# Records docs/demo.mp4 + docs/demo.gif from one live run: vhs docs/demo.tape
# Needs a working .env (python admin.py setup). Makes real 1Claw calls.
Output docs/demo.mp4
Output docs/demo.gif
Set Shell bash
Set FontSize 20
Set Theme "Dracula"
Set WindowBar Colorful
Set Width 1280
Set Height 720
Set Padding 20
Set TypingSpeed 25ms

Hide
Type "export PS1='andrei ~ ' && cd /home/ola/claude-projects/1claw-contest/Andrei/fastapi-jit" Enter
Type ".venv/bin/uvicorn app:app --port 8765 --log-level warning >/dev/null 2>&1 & PID=$! && sleep 3 && clear" Enter
Show

Type "# fastapi-jit: a FastAPI Depends() that reads the Stripe key from 1Claw on every request." Enter
Type "grep -n 'Depends' app.py | head -1" Enter
Wait@20s
Sleep 2s
Type "curl -s localhost:8765/charge; echo" Enter
Wait@20s
Sleep 3s
Type "# The server process never held it: no STRIPE, ONECLAW or key-shaped variable in its environ." Enter
Type "tr '\0' '\n' < /proc/$PID/environ | grep -ciE 'stripe|sk_|ocv_|oneclaw'" Enter
Wait@20s
Sleep 3s
Type "# Rotate the secret in 1Claw. The next request has a new fingerprint, no restart." Enter
Type ".venv/bin/python admin.py rotate" Enter
Wait@30s
Type "curl -s localhost:8765/charge; echo" Enter
Wait@20s
Sleep 3s
Type "# Out of scope: the agent may read fastapi-jit/** only. 1Claw says no." Enter
Type "curl -s -w ' HTTP %{http_code}\n' localhost:8765/payroll" Enter
Wait@20s
Sleep 5s

Hide
Type "kill $PID" Enter
