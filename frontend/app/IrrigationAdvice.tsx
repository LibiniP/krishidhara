"use client";

import { useCallback, useEffect, useState } from "react";
import { getAdviceHistory, getIrrigationAdvice, sendAdviceFeedback } from "./api";
import type {
  AdviceFeedback,
  AdviceHistory,
  RegisteredField,
  FarmWeather,
  IrrigationAdvice,
  IrrigationMethod,
  IrrigationSchedule,
} from "./api";
import { translations } from "./i18n";
import type { LanguageName, Strings } from "./i18n";
import { useSpeech, useTranslated, useTranslatedMap } from "./useSarvam";
import HelpTip from "./HelpTip";

// Labels added for "why this advice", feedback and history. Sarvam AI translates these
// from the English text; the hand-written Hindi/Kannada is only a fallback if Sarvam is unavailable.
const SARVAM_KEYS = [
  "whyTitle","whyIntro","whyNone","whyIrrigate","whyWait","fSoilMoisture","fForecastRain",
  "fRecentRain","fEt0","fAirTemp","fHumidity","didYouTitle","didIrrigated","didSkipped",
  "didSaved","histTitle","histEmpty","histSummary","histPending","histFollowed",
  "histDiffered","histWater","histWait",
  "schedTitle","schedMethod","schedDrip","schedSprinkler","schedFlood","schedToday","schedTomorrow",
  "schedMin","schedAssume","schedNoWindow","schedNoForecast","schedPartial","schedEarly",
  "schedEvening","schedCool","schedDry","schedCalm",
] as const;

type Props = {
  fields: RegisteredField[];
  weather: FarmWeather | null;
  language: LanguageName;
  t: Strings;
};

function DropMark() {
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true" focusable="false">
      <path
        d="M32 6c9 11 17 19 17 29a17 17 0 0 1-34 0C15 25 23 17 32 6z"
        fill="currentColor"
      />
      <path
        d="M24 36a8 8 0 0 0 8 8"
        fill="none"
        stroke="rgba(255,255,255,0.7)"
        strokeWidth="3"
        strokeLinecap="round"
      />
      <path
        d="M4 58c6-4 10-4 14 0s8 4 14 0 10-4 14 0 8 4 14 0"
        fill="none"
        stroke="currentColor"
        strokeWidth="3"
        strokeLinecap="round"
      />
    </svg>
  );
}

function SunMark() {
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true" focusable="false">
      <circle cx="32" cy="32" r="11" fill="currentColor" />
      <g stroke="currentColor" strokeWidth="4" strokeLinecap="round">
        <path d="M32 7v7M32 50v7M7 32h7M50 32h7M14.3 14.3l5 5M44.7 44.7l5 5M49.7 14.3l-5 5M19.3 44.7l-5 5" />
      </g>
    </svg>
  );
}

const LOCALES: Record<LanguageName, string> = { English: "en-IN", Hindi: "hi-IN", Kannada: "kn-IN" };

// "2026-11-29T05:00" is the field's own local time, so it is shown exactly as written.
function clock(iso: string, locale: string): string {
  const m = /T(\d{2}):(\d{2})/.exec(iso);
  if (!m) return iso;
  return new Date(Date.UTC(2000, 0, 1, Number(m[1]), Number(m[2]))).toLocaleTimeString(locale, {
    timeZone: "UTC",
    hour: "numeric",
    minute: "2-digit",
  });
}

function dayLabel(iso: string, today: string, t: Strings, locale: string): string {
  const day = iso.slice(0, 10);
  const diff = Math.round((Date.parse(day) - Date.parse(today)) / 86400000);
  if (diff === 0) return t.schedToday;
  if (diff === 1) return t.schedTomorrow;
  return new Date(Date.parse(day)).toLocaleDateString(locale, { timeZone: "UTC", day: "numeric", month: "short" });
}

function ScheduleCard({ schedule, t, locale }: { schedule: IrrigationSchedule; t: Strings; locale: string }) {
  const tagText: Record<string, string> = {
    early_morning: t.schedEarly,
    evening: t.schedEvening,
    cool: t.schedCool,
    dry: t.schedDry,
    calm: t.schedCalm,
  };
  return (
    <div className="schedule-card">
      <h4>{t.schedTitle}</h4>
      {schedule.sessions.length === 0 ? (
        <p className="why-none">{t.schedNoWindow}</p>
      ) : (
        <ul className="schedule-list">
          {schedule.sessions.map((s) => (
            <li key={s.start}>
              <div className="schedule-when">
                <small>{dayLabel(s.start, schedule.today, t, locale)}</small>
                <strong>{clock(s.start, locale)}</strong>
              </div>
              <div className="schedule-what">
                <strong>
                  {s.duration_min} {t.schedMin}
                </strong>
                <span>{s.amount_mm} mm</span>
                <div className="schedule-tags">
                  {s.tags.filter((x) => tagText[x]).map((x) => (
                    <i key={x}>{tagText[x]}</i>
                  ))}
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
      {schedule.notes.includes("no_forecast") && <p className="why-none">{t.schedNoForecast}</p>}
      {schedule.notes.includes("partial") && <p className="why-none">{t.schedPartial}</p>}
      <p className="schedule-assume">{t.schedAssume.replace("{rate}", String(schedule.rate_mm_per_hour))}</p>
    </div>
  );
}

export default function IrrigationAdvicePanel({ fields, weather, language, t: baseT }: Props) {
  const english = translations.English as Strings;
  const sources = SARVAM_KEYS.map((k) => english[k]);
  const words = useTranslatedMap(sources, language);
  const t: Strings = { ...baseT };
  if (language !== "English") {
    SARVAM_KEYS.forEach((k) => {
      const got = words[english[k]];
      const ok = got && got !== english[k] && (k !== "histSummary" || (got.includes("{n}") && got.includes("{m}")));
      if (ok) t[k] = got;
    });
  }

  const [fieldId, setFieldId] = useState<number | "">("");
  const [moisture, setMoisture] = useState("");
  const [advice, setAdvice] = useState<IrrigationAdvice | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // The model's explanation arrives in English. Sarvam AI translates it for the chosen language.
  const reason = useTranslated(advice?.reason ?? "", language);
  const voice = useSpeech();

  const selected = fieldId === "" ? fields[0]?.id : fieldId;

  const [method, setMethod] = useState<IrrigationMethod>("sprinkler");
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem("krishidhara:method");
      // eslint-disable-next-line react-hooks/set-state-in-effect
      if (saved === "drip" || saved === "sprinkler" || saved === "flood") setMethod(saved);
    } catch {
      /* storage may be blocked */
    }
  }, []);
  function chooseMethod(next: IrrigationMethod) {
    setMethod(next);
    try {
      window.localStorage.setItem("krishidhara:method", next);
    } catch {
      /* ignore */
    }
  }

  const [history, setHistory] = useState<AdviceHistory | null>(null);
  const [feedback, setFeedback] = useState<AdviceFeedback | null>(null);

  const loadHistory = useCallback(async () => {
    try {
      setHistory(await getAdviceHistory(5));
    } catch {
      /* history is optional; the advice itself still works */
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void loadHistory();
    // The Ask KrishiDhara chatbot announces new advice and saved answers.
    const refresh = () => void loadHistory();
    window.addEventListener("krishidhara:advice-changed", refresh);
    return () => window.removeEventListener("krishidhara:advice-changed", refresh);
  }, [loadHistory]);

  async function answer(choice: AdviceFeedback) {
    if (!advice?.advice_id) return;
    const next = feedback === choice ? null : choice;
    setFeedback(next);
    try {
      await sendAdviceFeedback(advice.advice_id, next);
      await loadHistory();
    } catch {
      setFeedback(feedback);
    }
  }

  async function check() {
    if (!selected) return;
    voice.stop();
    setLoading(true);
    setError("");
    setAdvice(null);
    setFeedback(null);

    // Use live weather from the dashboard when it is available.
    const next24h = weather?.forecast.slice(0, 8) ?? [];
    const body: Record<string, number | string> = { irrigation_method: method };

    if (moisture.trim() !== "") body.soil_moisture = Number(moisture);

    if (weather) {
      body.air_temperature = weather.current_weather.temperature;
      body.air_humidity = weather.current_weather.humidity;
      body.wind_speed = weather.current_weather.wind_speed;
      body.rainfall_mm = weather.current_weather.rainfall_mm;
      body.forecast_rainfall_mm = next24h.reduce(
        (sum, item) => sum + (item.rainfall_mm_3h || 0),
        0
      );
      if (next24h.length) {
        body.forecast_temperature = Math.max(...next24h.map((item) => item.temperature));
      }
    }

    try {
      setAdvice(await getIrrigationAdvice(selected, body));
      void loadHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to get advice.");
    } finally {
      setLoading(false);
    }
  }

  if (fields.length === 0) return null;

  const headline = advice
    ? advice.irrigation_required
      ? t.irrigateYes
      : t.irrigateNo
    : "";
  const percent = advice ? Math.round(advice.confidence * 100) : 0;

  // If translation failed the sentence is still English, so read it with the English voice.
  const voiceLanguage: LanguageName = reason.failed ? "English" : language;

  return (
    <section className="farm-details-card advice-card">
      <div className="advice-head">
        <div>
          <span className="eyebrow">{t.advEyebrow}</span>
          <h2>{t.advTitle}</h2>
          <p>{t.advIntro}</p>
        </div>
        <span className="advice-badge">{t.advBadge}</span>
      </div>

      <div className="advice-controls">
        <label>
          {t.field}
          <select value={selected ?? ""} onChange={(e) => setFieldId(Number(e.target.value))}>
            {fields.map((field) => (
              <option key={field.id} value={field.id}>
                {field.name} · {field.crop_type}
              </option>
            ))}
          </select>
        </label>

        <label>
          {t.moisture}
          <input
            type="number"
            min="0"
            max="100"
            placeholder={t.moisturePh}
            value={moisture}
            onChange={(e) => setMoisture(e.target.value)}
          />
        </label>

        <label>
          {t.schedMethod}
          <HelpTip id="method" language={language} align="right" />
          <select value={method} onChange={(e) => chooseMethod(e.target.value as IrrigationMethod)}>
            <option value="drip">{t.schedDrip}</option>
            <option value="sprinkler">{t.schedSprinkler}</option>
            <option value="flood">{t.schedFlood}</option>
          </select>
        </label>

        <button type="button" className="primary-button" onClick={check} disabled={loading}>
          {loading ? t.analysing : t.check}
        </button>
      </div>

      {error && <p className="error-message">{error}</p>}

      {advice && (
        <div className={`advice-result ${advice.irrigation_required ? "advice-yes" : "advice-no"}`}>
          <div className="advice-mark">
            {advice.irrigation_required ? <DropMark /> : <SunMark />}
          </div>

          <div className="advice-body">
            <h3>{headline}</h3>
            <p>{reason.loading ? t.translating : reason.translated}</p>

            <div className="advice-tools">
              <button
                type="button"
                className="voice-button"
                disabled={reason.loading || voice.state === "loading"}
                onClick={() =>
                  voice.state === "playing"
                    ? voice.stop()
                    : voice.speak(`${headline}. ${reason.translated}`, voiceLanguage)
                }
              >
                <span aria-hidden="true">{voice.state === "playing" ? "■" : "▶"}</span>
                {voice.state === "loading"
                  ? t.preparing
                  : voice.state === "playing"
                    ? t.stop
                    : t.listen}
              </button>

              {language !== "English" && !reason.loading && (
                <span className="advice-source">
                  {reason.failed ? t.translateFailed : t.translatedBy}
                </span>
              )}
            </div>
            {voice.error && <p className="error-message">{voice.error}</p>}
          </div>

          <div className="advice-figures">
            {advice.irrigation_required && (
              <div className="advice-amount">
                <strong>{advice.recommended_amount_mm}</strong>
                <span>{t.mmWater}</span>
                <small>
                  ≈ {advice.recommended_litres_per_acre.toLocaleString()} {t.perAcre}
                </small>
              </div>
            )}

            <div className="confidence">
              <div className="confidence-label">
                <span>{t.confidence}<HelpTip id="confidence" language={language} /></span>
                <strong>{percent}%</strong>
              </div>
              <div
                className="confidence-bar"
                role="img"
                aria-label={`${t.confidence} ${percent}%`}
              >
                <b style={{ width: `${percent}%` }} />
              </div>
            </div>
          </div>
        </div>
      )}

      {advice?.schedule && advice.irrigation_required && (
        <ScheduleCard schedule={advice.schedule} t={t} locale={LOCALES[language]} />
      )}

      {advice?.advice_id && (
        <div className="feedback-row">
          <span>{t.didYouTitle}<HelpTip id="feedback" language={language} align="right" /></span>
          <div>
            {(["irrigated", "skipped"] as const).map((choice) => (
              <button
                key={choice}
                type="button"
                className={`feedback-button${feedback === choice ? " is-on" : ""}`}
                aria-pressed={feedback === choice}
                onClick={() => answer(choice)}
              >
                {choice === "irrigated" ? t.didIrrigated : t.didSkipped}
              </button>
            ))}
          </div>
          {feedback && <small>{t.didSaved}</small>}
        </div>
      )}

      <div className="history-card">
        <h4>{t.histTitle}</h4>
        {history && history.summary.answered > 0 && (
          <p className="history-summary">
            {t.histSummary
              .replace("{n}", String(history.summary.followed))
              .replace("{m}", String(history.summary.answered))}
          </p>
        )}
        {!history || history.items.length === 0 ? (
          <p className="why-none">{t.histEmpty}</p>
        ) : (
          <ul className="history-list">
            {history.items.map((item) => (
              <li key={item.id}>
                <span className={`history-dot ${item.irrigation_required ? "water" : "wait"}`} aria-hidden="true" />
                <div>
                  <strong>
                    {item.field_name} · {item.irrigation_required ? t.histWater : t.histWait}
                    {item.irrigation_required ? ` ${item.recommended_amount_mm} mm` : ""}
                  </strong>
                  <small>
                    {item.created_at
                      ? new Date(item.created_at.endsWith("Z") || /[+-]\d\d:\d\d$/.test(item.created_at) ? item.created_at : item.created_at + "Z").toLocaleString(LOCALES[language], {
                          day: "numeric",
                          month: "short",
                          hour: "2-digit",
                          minute: "2-digit",
                        })
                      : ""}
                  </small>
                </div>
                <span
                  className={`history-tag ${
                    item.followed === null ? "pending" : item.followed ? "followed" : "differed"
                  }`}
                >
                  {item.followed === null
                    ? t.histPending
                    : item.followed
                      ? t.histFollowed
                      : t.histDiffered}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>

      <p className="advice-note">{t.advNote}</p>
    </section>
  );
}