"""Delivers an alert on three channels. Each sender returns (status, detail) and never raises.

  push  - browser Web Push (VAPID) via pywebpush
  sms   - Twilio REST API
  email - SendGrid v3 REST API

A channel whose keys are missing returns ("skipped", "<why>"), so the app works without any of them.
"""
import json
import re

import requests

from app import config

SEVERITY_ICON = {"info": "ℹ️", "warning": "⚠️", "critical": "🚨"}


def normalize_phone(phone: str) -> str | None:
    """Indian numbers: 10 digits -> +91XXXXXXXXXX. Anything already starting with + is kept."""
    p = re.sub(r"[^\d+]", "", phone or "")
    if p.startswith("+") and len(p) >= 11:
        return p
    if len(p) == 10:
        return "+91" + p
    if len(p) == 12 and p.startswith("91"):
        return "+" + p
    return None


# ---------------- Web Push ----------------
def send_push(subscriptions: list, title: str, body: str, url: str = "/") -> list:
    """Returns a list of (status, detail, dead_endpoint_or_None), one per subscription."""
    if not (config.VAPID_PRIVATE_KEY and config.VAPID_PUBLIC_KEY):
        return [("skipped", "no_keys|push keys (VAPID) are not set up on the server", None)]
    if not subscriptions:
        return [("skipped", "no_device|no phone or browser has turned on app notifications", None)]
    from pywebpush import WebPushException, webpush
    payload = json.dumps({"title": title, "body": body, "url": url})
    results = []
    for sub in subscriptions:
        info = {"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}}
        try:
            webpush(subscription_info=info, data=payload, vapid_private_key=config.VAPID_PRIVATE_KEY,
                    vapid_claims={"sub": config.VAPID_SUBJECT}, timeout=10)
            results.append(("sent", "ok|accepted by the browser push service", None))
        except WebPushException as e:
            code = getattr(e.response, "status_code", None)
            dead = sub.endpoint if code in (404, 410) else None   # browser unsubscribed
            results.append(("failed", f"error|push error {code or ''} {str(e)[:120]}".strip(), dead))
        except Exception as e:  # network etc.
            results.append(("failed", "error|" + str(e)[:150], None))
    return results


# ---------------- SMS (Twilio) ----------------
def send_telegram(text: str) -> tuple:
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


def send_sms(to_phone: str, text: str) -> tuple:
    twilio_ready = bool(config.TWILIO_ACCOUNT_SID and config.TWILIO_AUTH_TOKEN and config.TWILIO_FROM_NUMBER)
    if not twilio_ready and config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID:
        return send_telegram(text)
    if not (config.TWILIO_ACCOUNT_SID and config.TWILIO_AUTH_TOKEN and config.TWILIO_FROM_NUMBER):
        return "skipped", "no_keys|Twilio keys are not set up on the server"
    if not (to_phone or "").strip():
        return "skipped", "no_phone|no phone number is saved for this farmer or field"
    to = normalize_phone(to_phone)
    if not to:
        return "failed", "bad_phone|the phone number is not valid"
    try:
        r = requests.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{config.TWILIO_ACCOUNT_SID}/Messages.json",
            auth=(config.TWILIO_ACCOUNT_SID, config.TWILIO_AUTH_TOKEN),
            data={"To": to, "From": config.TWILIO_FROM_NUMBER, "Body": text[:1000]}, timeout=15)
        if r.status_code in (200, 201):
            # Twilio only confirms it ACCEPTED the message; the phone network delivers it afterwards.
            try:
                sid = (r.json() or {}).get("sid", "")
            except Exception:
                sid = ""
            return "sent", f"ok|accepted by Twilio for {to[:-4]}**** (id {sid})"
        return "failed", f"error|Twilio {r.status_code}: {r.text[:150]}"
    except Exception as e:
        return "failed", "error|" + str(e)[:150]


# ---------------- Email (SendGrid) ----------------
def send_email(to_email: str, subject: str, body: str, html: str | None = None) -> tuple:
    if not (config.SENDGRID_API_KEY and config.SENDGRID_FROM_EMAIL):
        return "skipped", "no_keys|SendGrid keys are not set up on the server"
    if not to_email:
        return "skipped", "no_email|no email address is saved (supervisor email for this field, or the farmer email)"
    try:
        r = requests.post(
            "https://api.sendgrid.com/v3/mail/send",
            headers={"Authorization": f"Bearer {config.SENDGRID_API_KEY}"},
            json={"personalizations": [{"to": [{"email": to_email}]}],
                  "from": {"email": config.SENDGRID_FROM_EMAIL, "name": "KrishiDhara"},
                  "subject": subject,
                  "content": [{"type": "text/plain", "value": body}] + ([{"type": "text/html", "value": html}] if html else [])},
            timeout=15)
        if r.status_code in (200, 202):
            return "sent", "ok|accepted by SendGrid"
        return "failed", f"error|SendGrid {r.status_code}: {r.text[:150]}"
    except Exception as e:
        return "failed", "error|" + str(e)[:150]
