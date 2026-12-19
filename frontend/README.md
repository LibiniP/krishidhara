# KrishiDhara frontend

Mobile-first Progressive Web App for the KrishiDhara irrigation advisor, built with
[Next.js](https://nextjs.org) (App Router), React and TypeScript. It talks to the FastAPI backend in `../backend`.

## What is in here

| Path | Purpose |
|---|---|
| `app/page.tsx` | Main screen: field overview, tabs and navigation |
| `app/api.ts` | All calls to the backend API |
| `app/i18n.ts`, `app/sarvamUi.ts`, `app/useSarvam.ts` | English / Hindi / Kannada UI text and Sarvam AI translation and voice |
| `app/IrrigationAdvice.tsx`, `app/WaterUsageChart.tsx`, `app/MetricChart.tsx` | Irrigation advice and Recharts charts |
| `app/AlertsPanel.tsx`, `app/AlertControls.tsx`, `app/AlertSpeaker.tsx` | Alerts, per-field settings, spoken alerts |
| `app/ChatBot.tsx`, `app/MicButton.tsx` | Assistant chat with voice input |
| `public/sw.js`, `public/manifest.json`, `public/offline.html` | Service worker, web app manifest and offline page (PWA and web push) |

## Run it

```bash
npm ci
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local
npm run dev                       # http://localhost:3000
```

The backend must be running (see the project `README.md`). `NEXT_PUBLIC_API_URL` is compiled into the build,
so set it before `npm run build` when deploying.

## Checks

```bash
npx tsc --noEmit   # type check
npm run lint
npm run build
```

These run in CI (`.github/workflows/ci.yml`).
