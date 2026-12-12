"""Puts the Telegram sender back into backend/app/services/notifier.py.
Run from the PROJECT ROOT (the folder that holds backend and frontend):   python add_telegram.py
Saves notifier.py.before_telegram first. If anything looks different from expected, it changes nothing and says why."""
import os, re, shutil, sys

P = os.path.join("backend", "app", "services", "notifier.py")
C = os.path.join("backend", "app", "config.py")
if not os.path.exists(P):
    sys.exit("Not found: " + P + "  (run this from the project root)")
s = open(P, encoding="utf-8").read()
cfg = open(C, encoding="utf-8").read() if os.path.exists(C) else ""

if "send_telegram" in s:
    sys.exit("notifier.py already has send_telegram. Nothing to do here, so the problem is somewhere else.")
problems = []
if "import requests" not in s: problems.append("notifier.py has no 'import requests'")
if not re.search(r"^from app import config|^import app\.config|^from app\.config", s, re.M) and "config." not in s:
    problems.append("notifier.py does not import config")
if "TELEGRAM_BOT_TOKEN" not in cfg or "TELEGRAM_CHAT_ID" not in cfg:
    problems.append("config.py has no TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID")
m = re.search(r"^def send_sms\((.*?)\)\s*(->\s*[^:]+)?:[ \t]*\n", s, re.M | re.S)
if not m:
    problems.append("could not find 'def send_sms(...)' in notifier.py")
elif not re.search(r"\btext\b", m.group(1)):
    problems.append("send_sms has no parameter called 'text' (it has: %s)" % " ".join(m.group(1).split()))
if problems:
    print("Nothing was changed. Problems:")
    for p in problems: print("  -", p)
    sys.exit(1)

FUNC = '''def send_telegram(text: str) -> tuple:
    """Free alert channel: sends the message to your Telegram bot chat."""
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": config.TELEGRAM_CHAT_ID, "text": text[:4000]}, timeout=15)
        if r.status_code == 200:
            return "sent", "ok|sent by Telegram bot (free)"
        return "failed", f"error|Telegram {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return "failed", "error|" + str(e)[:150]


'''
HOOK = '''    twilio_ready = bool(config.TWILIO_ACCOUNT_SID and config.TWILIO_AUTH_TOKEN and config.TWILIO_FROM_NUMBER)
    if not twilio_ready and config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID:
        return send_telegram(text)
'''
body_start = m.end()
# keep a docstring (if any) above the new lines
d = re.match(r'([ \t]+)(?:"""|\'\'\')', s[body_start:])
if d:
    q = s[body_start:].lstrip()[:3]
    end = s.find(q, body_start + s[body_start:].find(q) + 3)
    body_start = s.find("\n", end) + 1
s = s[:body_start] + HOOK + s[body_start:]
s = s[:m.start()] + FUNC + s[m.start():]
shutil.copy2(P, P + ".before_telegram")
open(P, "w", encoding="utf-8", newline="").write(s)
compile(s, P, "exec")
print("Telegram sender added to notifier.py (backup: notifier.py.before_telegram). Now rebuild the backend:")
print("  docker compose -p backend up -d --build backend")
