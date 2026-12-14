# Records docs/demo.mp4 + docs/demo.gif from one live run: vhs docs/demo.tape
# Needs a working .env (python admin.py setup). Makes real 1Claw calls.
Output docs/terminal.mp4
Set Shell bash
Set FontSize 20
Set Theme "TokyoNight"
Set WindowBar ColorfulRight
Set Width 1280
Set Height 720
Set Padding 20
Set TypingSpeed 25ms

Hide
Type "export PS1='[andrei]> ' && cd /home/ola/claude-projects/1claw-contest/Andrei/current/fastapi-jit" Enter
Type ".venv/bin/uvicorn app:app --port 8765 --log-level warning >/dev/null 2>&1 & PID=$! && sleep 3 && clear" Enter
Show

Type "# THREAT: a Stripe key in os.environ leaks via a crash dump or /proc. DEFENSE: fastapi-jit reads it from 1Claw per request" Enter
Type "grep -n 'Depends' app.py | head -1" Enter
Wait@20s
Sleep 2s
Type "curl -s localhost:8765/charge; echo" Enter
Wait@20s
Sleep 3s
Type "# RESULT: the server's environ has no STRIPE, ONECLAW or key-shaped variable." Enter
Type "tr '\0' '\n' < /proc/$PID/environ | grep -ciE 'stripe|sk_|ocv_|oneclaw'" Enter
Wait@20s
Sleep 3s
Type "# DEFENSE: rotate it in 1Claw. Next request, new fingerprint, no restart." Enter
Type ".venv/bin/python admin.py rotate" Enter
Wait@30s
Type "curl -s localhost:8765/charge; echo" Enter
Wait@20s
Sleep 3s
Type "# THREAT: the app asks for a path outside fastapi-jit/**. 1Claw: 403." Enter
Type "curl -s -w ' HTTP %{http_code}\n' localhost:8765/payroll" Enter
Wait@20s
Sleep 5s

Hide
Type "kill $PID" Enter
