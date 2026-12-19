# 🌾 KrishiDhara — Smart Irrigation Advisor

**KrishiDhara** helps a farmer decide **whether to irrigate, how much water to use, and when to start**.
It combines live weather, soil-moisture sensor readings and a trained machine-learning model, then tells the
farmer in **English, Hindi or Kannada** (text and voice) and sends alerts to their phone when something needs attention.

> Built as an Infosys Springboard virtual-internship project at Amrita Vishwa Vidyapeetham, Bengaluru.

---

## Contents

1. [Features](#features)
2. [How it works](#how-it-works)
3. [Tech stack](#tech-stack)
4. [The machine-learning model](#the-machine-learning-model)
5. [Quick start (Docker)](#quick-start-docker)
6. [Configuration (`.env`)](#configuration-env)
7. [Setting up alerts](#setting-up-alerts)
8. [Voice and languages](#voice-and-languages)
9. [API overview](#api-overview)
10. [Project structure](#project-structure)
11. [Deployment](#deployment)
12. [Known limitations](#known-limitations)
13. [Security notes](#security-notes)
14. [Author](#author)

---

## Features

| Area | What it does |
|---|---|
| **Accounts** | Register, log in and log out. Passwords are hashed (Argon2) and sessions use JWT. Each farmer sees only their own data. |
| **Fields** | Add, edit and view fields: name, location, size with units, crop type, growth stage, soil type and irrigation method. Every field belongs to one farmer. |
| **Sensors** | Register a sensor ID, map it to a field, and receive soil-moisture readings over the REST API. The latest reading and its timestamp are shown. Out-of-range values are rejected, and stale, flat-lined or failed sensors are detected. Real sensor readings and modelled readings are kept separate and labelled. |
| **Weather** | Live, location-based weather from **Open-Meteo**: temperature, humidity, rainfall and the forecast. API errors are handled, and no mock data is shown. |
| **Prediction** | A FastAPI endpoint uses the latest sensor reading and the weather forecast to predict whether to irrigate and how many millimetres of water. Missing or stale inputs are handled. Every prediction lists the factors that pushed it. |
| **Schedule optimizer** | Turns "irrigate 40 mm" into a start time and duration. It scores the next 48 hours of forecast, prefers early morning, avoids midday heat, strong wind and coming rain, and splits long jobs into sessions based on the irrigation method (drip, sprinkler or flood). |
| **History** | Irrigation advice and water usage are stored and can be retrieved by field and date. Sensor history lives in a **TimescaleDB** hypertable. |
| **Alerts** | Drought risk, over-watering and sensor failure. Each alert moves through New → Notified → Seen → Resolved. Reminders repeat every 6 hours (critical) or 12 hours (warning). Channels: **web push**, **email** and **Telegram**, with per-field severity limits and test buttons. |
| **Reports** | Download field reports as PDF or CSV. |
| **Ask KrishiDhara** | A chat assistant (Google Gemini) answers farm questions. Gemini only words the answer. The numbers come from Open-Meteo and the ML model. |
| **Languages and voice** | English, Hindi and Kannada. Sarvam AI reads advice aloud and listens to spoken questions. |
| **PWA** | Installable on a phone, with a service worker for push notifications and an offline page. |

## How it works

```
 Sensor / farmer ──► Next.js app (PWA) ──► FastAPI backend ──► PostgreSQL + TimescaleDB
                          │                     │   │
                          │                     │   ├──► Open-Meteo        (weather, forecast, ET0)
                          │                     │   ├──► ML model          (irrigate? how much?)
                          │                     │   ├──► Schedule optimizer (when to start)
                          │                     │   └──► Sarvam AI / Gemini (translation, voice, chat)
                          ▼                     ▼
                  Web push · Email · Telegram  ◄── Alert engine
```

1. A reading arrives for a field, either from a sensor over REST or from the weather-model estimate.
2. The backend checks the reading is valid and fresh, then combines it with the forecast, crop, growth stage and soil type.
3. The model predicts whether irrigation is needed and how much water. The optimizer picks the best start time.
4. The dashboard shows the advice in the farmer's language. If the situation is risky, the alert engine notifies them.

Alerts are checked when the app is opened, when a tab is switched, when **Check now** is pressed, and after a new reading is saved. There is no background timer.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React, TypeScript, PWA service worker |
| Backend | FastAPI, SQLAlchemy, Pydantic, JWT, Argon2 |
| Database | PostgreSQL 16, with the **TimescaleDB** extension in production |
| ML | scikit-learn (Gradient Boosting, Random Forest, Logistic Regression), an LSTM comparison, MLflow tracking |
| External services | Open-Meteo (weather), Sarvam AI (translation and voice), Google Gemini (chat) |
| Notifications | Web Push (VAPID), Gmail SMTP or SendGrid, Telegram Bot API, optional Twilio |
| Packaging | Docker and Docker Compose, Caddy for HTTPS |

## The machine-learning model

**Task:** from soil moisture, weather, forecast rain, crop, growth stage and soil type, predict *irrigate or wait*, and *how many mm of water*.

**Data:** 16,000 rows covering 80 fields, 2015–2025, built from Open-Meteo data for Belagavi.

**Evaluation:** a time-based split, so the model is tested on years it never saw.
Training uses 2015–2022 (11,586 rows) and testing uses 2023–2025 (4,414 rows).

| Model | Accuracy | F1 | ROC-AUC |
|---|---|---|---|
| **Gradient Boosting (selected)** | **94.2 %** | **94.6 %** | 95.2 % |
| Random Forest | 93.1 % | 93.6 % | 95.0 % |
| Logistic Regression (baseline) | 91.2 % | 92.0 % | 94.7 % |

> **Read these scores with care.** The labels are simulated from agronomic rules (see the honest note below), so these numbers show how well the model reproduces that rule-based policy on unseen years. They are not accuracy on a real farm.

The majority-class baseline is 53.8 %. The water-amount model reaches an MAE of about 0.17 mm.
An **LSTM** (7-reading window) was trained on the same split for comparison. Its results and the comparison chart are in `backend/ml/reports/`. Gradient Boosting stays selected because the data is small and tabular, which suits tree models.

**Why F1?** Accuracy shows how often the model is right. F1 also checks that it does not *miss* a needed watering and does not *waste* water.

> **Honest note on the data.** Weather, evapotranspiration (ET0) and soil temperature are **real**. Soil moisture is a weather-model estimate.
> The crop, growth-stage and soil assignment, and the irrigate / don't-irrigate label and amount, are **simulated** from agronomic rules
> (a crop × stage threshold, a skip when rain is forecast, and 5 % noise). The model learns that policy, so the accuracy measures agreement with
> it on unseen years. It is **not** proof of water savings on a real farm.

**Retrain:**

```bash
cd backend/ml
python train_model.py        # rebuilds the dataset, model and reports (logs to MLflow)
```

The trained model is saved to `backend/app/ml_models/irrigation_model.joblib`.

## Quick start (Docker)

**You need:** Docker Desktop and Git.

```bash
git clone https://github.com/LibiniP/krishidhara.git
cd krishidhara

# 1. create your settings file (see "Configuration" below)
cp backend/.env.example backend/.env       # Windows PowerShell: Copy-Item backend\.env.example backend\.env

# 2. build and start everything
docker compose up --build -d

# 3. check it is running
docker compose ps
```

| What | Address |
|---|---|
| App | http://localhost:3000 |
| API | http://localhost:8000 |
| API docs (Swagger) | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |

Open http://localhost:3000 (use exactly this address, because the backend only accepts the origins listed in `CORS_ORIGINS`), register a farmer account, and add your first field.

**Useful commands**

```bash
docker compose logs -f backend      # watch the backend log
docker compose up -d --build        # rebuild after code changes
docker compose down                 # stop (keeps your data)
```

> ⚠️ Never run `docker compose down -v`. The `-v` deletes the database volume and all your data.

**Run without Docker (for development)**

```bash
# backend (from the backend folder)
python -m venv venv && venv\Scripts\activate       # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# frontend (from the frontend folder)
npm install
npm run dev
```

You still need a running PostgreSQL database and a correct `DATABASE_URL`.

## Configuration (`.env`)

Copy `backend/.env.example` to `backend/.env` and fill in the values. A channel or service with no key is simply skipped.

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Signs login tokens. Use a long random string. |
| `DATABASE_URL` | PostgreSQL connection string. |
| `CORS_ORIGINS` | Addresses allowed to call the API, comma-separated. |
| `SARVAM_API_KEY` | Hindi/Kannada translation of advice, text-to-speech and speech-to-text. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | The "Ask KrishiDhara" chat assistant. |
| `ALERT_CHECK_MINUTES` | How often the alert check may re-run for a field. |
| `VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY`, `VAPID_SUBJECT` | Web push keys. |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Free "SMS-style" alerts through a Telegram bot. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` | Email through Gmail (recommended). |
| `SENDGRID_API_KEY`, `SENDGRID_FROM_EMAIL` | Email through SendGrid (used only if SMTP is empty). |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER` | Optional real SMS. If set, it takes priority over Telegram. |

**Never commit `.env`.** It is listed in `.gitignore`. The Docker container reads the values only when it is created, so after editing `.env` run `docker compose up -d --force-recreate backend`.

## Setting up alerts

Open **Alert settings** in the app, choose a field, tick the channels you want, set the minimum severity, and press the **Send test** buttons.
The full guide is in [`ALERTS_SETUP.md`](ALERTS_SETUP.md). The short version:

**Web push**
1. Run `python backend/scripts/generate_vapid.py` **once** and paste the three lines it prints into `.env`.
2. Do not regenerate the keys later. Each new key invalidates every subscribed device, and each device then has to turn notifications off and on again.
3. In the app, press the bell → **Turn on** and allow the permission.
4. Push needs **HTTPS** (or `localhost`). On an iPhone, add the site to the Home Screen first and open it from there.

**Email (Gmail)**
1. Turn on 2-step verification on the Google account.
2. Create an app password at <https://myaccount.google.com/apppasswords>.
3. Set `SMTP_USER` to the Gmail address and `SMTP_PASSWORD` to the 16-character app password.
4. Set a **Supervisor email** you can open on each field. Alerts and tests go to it, or to the farmer's account email if it is blank.

**Telegram (free)**
1. In Telegram, message **@BotFather**, send `/newbot` and copy the token.
2. Open your new bot, press **Start**, and send any message.
3. Open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy the number after `"chat":{"id":`.
4. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`, leave the `TWILIO_*` values empty, and recreate the backend.

## Voice and languages

- **Interface text:** English, Hindi and Kannada. The Hindi and Kannada text is hand-written, so it loads instantly and costs nothing.
- **Voice:** the **Listen** button reads advice and alerts aloud, and **Ask by voice** turns a spoken question into text, both through Sarvam AI. Sarvam bills per account, so check your credits if voice stops working with a "No credits available" message.
- **Fallback:** if Sarvam is unavailable, **Listen** uses the browser's own voice. English and Hindi usually work. Kannada depends on the voices installed on the device.
- **Translation:** Sarvam translates only new advice text and a few voice labels, and the results are cached.

## API overview

Interactive docs are at `/docs`. Most routes need a login token (`Authorization: Bearer <token>`).

| Prefix | Purpose |
|---|---|
| `/auth` | Register, log in, current user |
| `/fields` | Create, list, update and delete fields |
| `/readings`, `/soil-moisture` | Sensor registration, ingestion and latest readings |
| `/weather` | Live weather and forecast for a field |
| `/predict/{field_id}` | Irrigation prediction with explanation and schedule |
| `/advice` | Stored irrigation advice and water-use history |
| `/alerts` | Alerts, alert settings, push subscription, test sends |
| `/reports` | PDF and CSV downloads |
| `/language` | Translation and voice (Sarvam AI) |
| `/chat` | "Ask KrishiDhara" |
| `/monitoring`, `/model` | Sensor health and model information |
| `/health` | Liveness check |

## Project structure

```
krishidhara/
├── backend/
│   ├── app/
│   │   ├── main.py             # app, routers, startup
│   │   ├── models.py, schemas.py, security.py, database.py, db_migrate.py
│   │   ├── routes/             # auth, fields, readings, weather, predict, alerts, reports, ...
│   │   ├── services/           # predictor, scheduler, alert_engine, notifier, sarvam, gemini, open_meteo ...
│   │   └── ml_models/          # trained model and comparison results
│   ├── ml/                     # train_model.py and reports
│   ├── scripts/                # generate_vapid.py
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── app/                    # page.tsx, i18n.ts, AlertControls, ChatBot, WeatherPanel, ...
│   ├── public/                 # sw.js (service worker), icons, offline page
│   └── Dockerfile
├── docker-compose.yml          # local run
├── docker-compose.prod.yml     # production (TimescaleDB, Caddy)
├── ALERTS_SETUP.md
├── DEPLOYMENT.md
└── README.md
```

## Deployment

The production setup runs on one small cloud server with Docker. Caddy gives free HTTPS, which web push on phones needs.
Step-by-step instructions are in [`DEPLOYMENT.md`](DEPLOYMENT.md). In short:

1. Create an Ubuntu server and install Docker.
2. Point two names (for example free DuckDNS names) at its IP address, one for the app and one for the API.
3. Clone the repository on the server and create the server `.env`.
4. Run `docker compose -f docker-compose.prod.yml up -d --build` and check `/health`.

Production uses the TimescaleDB image, and `sensor_readings` is converted to a hypertable on first start. Back up the database with `pg_dump` before changing database images.

## Known limitations

- Sensor input is **REST only**. MQTT is not implemented.
- The training labels are **simulated** from agronomic rules, as described above, so the 94 % shows policy agreement and not field-proven savings.
- Alerts run on app activity, not on a background timer, so a farmer who never opens the app gets no new alert checks.
- Telegram alerts go to **one chat** per deployment. Real per-farmer SMS needs a provider such as Twilio or MSG91 (and DLT registration in India).
- Voice features depend on Sarvam credits and the device's microphone and speaker.
- Kannada browser voice is not available on every device.

## Security notes

- Passwords are hashed with Argon2, logins use JWT, and every query is scoped to the signed-in farmer.
- CORS only allows the origins in `CORS_ORIGINS`.
- API keys, the VAPID private key and passwords live in `.env`, which is never committed.
- Keep database dumps (`*.dump`) and SSH keys (`*.pem`) out of the repository.

## Author

**Libini P** — Amrita Vishwa Vidyapeetham, Bengaluru
Infosys Springboard Virtual Internship · [github.com/LibiniP](https://github.com/LibiniP)
