import os
from dotenv import load_dotenv

# Load variables from the backend .env file.
load_dotenv()

REPORT_UTC_OFFSET_MINUTES = int(os.getenv("REPORT_UTC_OFFSET_MINUTES", "330"))
APP_NAME = os.getenv("APP_NAME", "Smart Irrigation System")
DEBUG = os.getenv("DEBUG", "False").lower() == "true"

WEATHER_API_KEY = os.getenv("WEATHER_API_KEY", "")
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "")
DATABASE_URL = os.getenv("DATABASE_URL", "")

# Ask KrishiDhara chatbot (Google Gemini). Get a key at https://aistudio.google.com/apikey
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# ---- Alerts and notifications (optional - a channel with no keys is skipped) ---
CORS_ORIGINS = os.getenv(
    "CORS_ORIGINS",
    "http://127.0.0.1:3000,http://localhost:8000"
).split(",")
# Web Push: run  python scripts/generate_vapid.py  and paste the 3 lines it prints
VAPID_PRIVATE_KEY=os.getenv("VAPID_PRIVATE_KEY", "")
VAPID_PUBLIC_KEY=os.getenv("VAPID_PUBLIC_KEY", "")
VAPID_SUBJECT = os.getenv(
    "VAPID_SUBJECT",
    "mailto:plibini05@gmail.com"
)
# Twilio SMS
TWILIO_ACCOUNT_SID=os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN=os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER=os.getenv("TWILIO_FROM_NUMBER", "")
# SendGrid email
SENDGRID_API_KEY=os.getenv("SENDGRID_API_KEY", "")
SENDGRID_FROM_EMAIL=os.getenv("SENDGRID_FROM_EMAIL", "")

# Check a field straight away when a new sensor reading is saved (in addition to the timed check)
ALERT_ON_READING = os.getenv("ALERT_ON_READING", "true").lower() == "true"

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
SMS_CONFIGURED = bool(
    (TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and TWILIO_FROM_NUMBER)
    or (TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)
)

