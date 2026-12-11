# Alerts, notifications, reports: how to switch each part on

## Backend (.env)
Nothing is required to start. A channel with no keys is skipped and shows "not sent" in the alert card.

**Web Push (free)**
1. `python backend/scripts/generate_vapid.py`
2. Paste the 3 lines it prints into `backend/.env`.
3. Open the site on **http://localhost:3000 or an https:// address** (browsers only allow push there), press "Turn on notifications".

**SMS (Twilio)** - twilio.com -> get Account SID, Auth Token, and a phone number that can send SMS to India (a trial account can only text numbers you verified):
`TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER=+1...`

**Email (SendGrid)** - sendgrid.com -> API key + verify the sender address:
`SENDGRID_API_KEY`, `SENDGRID_FROM_EMAIL`

Restart the backend. In the dashboard -> "Alert limits for this field" tick SMS / Email, add the supervisor email, Save, then use the "Send test" buttons.

## When alerts are checked (no background timer)
A check runs (1) when you press "Check now", (2) right after a soil-moisture reading is saved, and (3) when the app is
opened or refreshed or a bottom tab is switched (at most once a minute per field).
A closed app checks nothing, so a sensor that went silent is found the next time someone opens the app.

## When SMS and email are sent
- Irrigation needed (drought risk, or the ML model says water is needed): SMS and email are sent on every channel that is
  switched on, whatever the minimum severity. Email goes to the supervisor email, or the farmer's own email if none is saved.
- Over-watering and sensor problems follow the minimum severity chosen for each channel.
- Severities used: Warning and Critical.

## Lifecycle
New -> Notified -> Seen (farmer pressed "I have seen this") -> Resolved (problem gone, set automatically).
Seen is NOT resolved. One open alert per field and problem; reminders every 6 h (critical) / 12 h (warning) while unresolved; worse severity notifies at once.

## Database update (existing database)
The backend adds the new columns by itself on start. Manual equivalent (PostgreSQL):

    ALTER TABLE alerts ADD COLUMN IF NOT EXISTS resolved_at TIMESTAMPTZ;
    ALTER TABLE alerts ADD COLUMN IF NOT EXISTS last_notified_at TIMESTAMPTZ;
    ALTER TABLE alerts ADD COLUMN IF NOT EXISTS last_checked_at TIMESTAMPTZ;
    ALTER TABLE alerts ADD COLUMN IF NOT EXISTS reminder_count INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE alert_settings ADD COLUMN IF NOT EXISTS critical_reminder_hours DOUBLE PRECISION NOT NULL DEFAULT 6;
    ALTER TABLE alert_settings ADD COLUMN IF NOT EXISTS warning_reminder_hours DOUBLE PRECISION NOT NULL DEFAULT 12;

## Tests
    cd backend
    pip install pytest httpx
    python -m pytest -q tests


## Languages and voice (Sarvam AI)
There is no hand-written Hindi or Kannada. Alerts, SMS, push and the app's text are translated from English by Sarvam AI
(SARVAM_API_KEY must be set). Each sentence is translated once and kept (database table translation_cache, and the browser).
If Sarvam cannot translate something, the English text is shown, so nothing is ever missing.
Voice: "Listen" on an alert and on advice (Sarvam text-to-speech); "Ask by voice" records a question, Sarvam turns it into text
(speech-to-text) and KrishiDhara answers it.
Tip: open the app once in Hindi and once in Kannada after deploying, so the sentences are translated and saved for everyone.
