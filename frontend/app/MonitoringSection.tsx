"use client";

import { useEffect, useState } from "react";
import { getFieldMonitoring } from "./api";
import type { FieldMonitoring, MonitoringPeriod, RegisteredField } from "./api";
import { translations } from "./i18n";
import type { LanguageName, Strings } from "./i18n";
import { useTranslatedMap } from "./useSarvam";

// Labels are translated by Sarvam AI from the English text.
// The hand-written Hindi/Kannada in i18n.ts is only a fallback if Sarvam is unavailable.
const LABEL_KEYS = [
  "monEyebrow", "monTitle", "monIntro", "monField", "mon24h", "mon7d", "mon30d",
  "monMoisture", "monTemp", "monHumidity", "monRain", "monSource", "monSensor", "monTotal",
  "monNoData", "monLoading", "monError", "monNoField", "monNote",
] as const;

const LOCALES: Record<LanguageName, string> = { English: "en-IN", Hindi: "hi-IN", Kannada: "kn-IN" };
const PERIODS: MonitoringPeriod[] = ["24h", "7d", "30d"];

type Props = { fields: RegisteredField[]; language: LanguageName; t: Strings };

// "2026-11-28T15:00" is the field's local time. Show it exactly as written.
function labelFor(iso: string, period: MonitoringPeriod, locale: string): string {
  const m = /(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(iso);
  if (!m) return iso;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]));
  if (period === "24h") {
    return d.toLocaleTimeString(locale, { timeZone: "UTC", hour: "numeric" });
  }
  return d.toLocaleDateString(
    locale,
    period === "7d" ? { timeZone: "UTC", weekday: "short" } : { timeZone: "UTC", day: "numeric", month: "short" }
  );
}

function Chart({
  title,
  unit,
  values,
  labels,
  bars = false,
  source,
  totalLabel,
  noData,
}: {
  title: string;
  unit: string;
  values: (number | null)[];
  labels: string[];
  bars?: boolean;
  source: string | null;
  totalLabel: string;
  noData: string;
}) {
  const width = 520;
  const height = 180;
  const padX = 34;
  const padY = 25;
  const real = values.filter((v): v is number => v !== null);
  const hasData = real.length > 0;

  let min = 0;
  let max = 1;
  if (hasData) {
    if (bars) {
      max = Math.max(...real, 1) * 1.2;
    } else {
      const lo = Math.min(...real);
      const hi = Math.max(...real);
      const span = Math.max(hi - lo, 2);
      min = lo - span * 0.2;
      max = hi + span * 0.2;
    }
  }
  const x = (i: number) => padX + (i * (width - padX * 2)) / Math.max(values.length - 1, 1);
  const y = (v: number) => height - padY - ((v - min) / (max - min)) * (height - padY * 2);

  // Draw a separate line for each run of readings (a missing hour leaves a gap).
  const runs: { x: number; y: number }[][] = [];
  if (!bars) {
    let run: { x: number; y: number }[] = [];
    values.forEach((v, i) => {
      if (v === null) {
        if (run.length) runs.push(run);
        run = [];
      } else {
        run.push({ x: x(i), y: y(v) });
      }
    });
    if (run.length) runs.push(run);
  }

  const headline = !hasData
    ? "—"
    : bars
      ? `${Math.round(real.reduce((a, b) => a + b, 0) * 10) / 10}${unit}`
      : `${real[real.length - 1]}${unit}`;

  const step = labels.length > 12 ? Math.ceil(labels.length / 5) : 1;
  const shown = labels.map((l, i) => (i % step === 0 || i === labels.length - 1 ? l : null));

  return (
    <div className="chart-card">
      <div className="chart-heading">
        <div>
          <h3>{title}</h3>
          <span>
            {bars ? `${totalLabel} · ` : ""}
            {unit}
            {source ? ` · ${source}` : ""}
          </span>
        </div>
        <strong>{headline}</strong>
      </div>

      {hasData ? (
        <svg viewBox={`0 0 ${width} ${height}`} className="chart-svg" role="img" aria-label={`${title} ${headline}`}>
          {[0, 1, 2, 3].map((line) => {
            const yy = padY + line * ((height - padY * 2) / 3);
            return (
              <line key={line} x1={padX} y1={yy} x2={width - padX} y2={yy} stroke="#E7EDE5" strokeWidth="1" strokeDasharray="4 5" />
            );
          })}
          <text x={4} y={padY + 4} fontSize="11" fill="#6b7f70">
            {Math.round(max * 10) / 10}
          </text>
          <text x={4} y={height - padY + 4} fontSize="11" fill="#6b7f70">
            {Math.round(min * 10) / 10}
          </text>

          {bars
            ? values.map((v, i) => {
                if (v === null || v <= 0) return null;
                const bw = Math.min(26, ((width - padX * 2) / values.length) * 0.6);
                return (
                  <rect key={i} x={x(i) - bw / 2} y={y(v)} width={bw} height={Math.max(1, height - padY - y(v))} rx="3" fill="#2f66a8" opacity="0.85" />
                );
              })
            : runs.map((run, k) => (
                <g key={k}>
                  {run.length > 1 && (
                    <>
                      <polygon
                        points={`${run.map((p) => `${p.x},${p.y}`).join(" ")} ${run[run.length - 1].x},${height - padY} ${run[0].x},${height - padY}`}
                        fill="#DCEBDD"
                        opacity="0.65"
                      />
                      <polyline
                        points={run.map((p) => `${p.x},${p.y}`).join(" ")}
                        fill="none"
                        stroke="#378052"
                        strokeWidth="3.5"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      />
                    </>
                  )}
                  {run.map((p, i) => (
                    <circle key={i} cx={p.x} cy={p.y} r={values.length > 12 ? 2.5 : 4} fill="#378052" stroke="white" strokeWidth={values.length > 12 ? 1 : 2} />
                  ))}
                </g>
              ))}
        </svg>
      ) : (
        <p className="weather-note chart-empty">{noData}</p>
      )}

      <div className="chart-labels">
        {shown.map((l, i) => l !== null && <span key={i}>{l}</span>)}
      </div>
    </div>
  );
}

export default function MonitoringSection({ fields, language, t: baseT }: Props) {
  const english = translations.English as Strings;
  const words = useTranslatedMap(LABEL_KEYS.map((k) => english[k]), language);
  const t: Strings = { ...baseT };
  if (language !== "English") {
    LABEL_KEYS.forEach((k) => {
      const got = words[english[k]];
      if (got && got !== english[k]) t[k] = got;
    });
  }

  const [period, setPeriod] = useState<MonitoringPeriod>("24h");
  const [fieldId, setFieldId] = useState<number | "">("");
  const selected = fieldId === "" ? fields[0]?.id : fieldId;
  const key = selected ? `${selected}:${period}` : "";

  const [result, setResult] = useState<{ key: string; data?: FieldMonitoring; failed?: boolean } | null>(null);

  useEffect(() => {
    if (!selected) return;
    let cancelled = false;
    getFieldMonitoring(selected, period)
      .then((data) => !cancelled && setResult({ key: `${selected}:${period}`, data }))
      .catch(() => !cancelled && setResult({ key: `${selected}:${period}`, failed: true }));
    return () => {
      cancelled = true;
    };
  }, [selected, period]);

  const current = result?.key === key ? result : null; // anything else is still loading
  const data = current?.data;
  const locale = LOCALES[language];
  const labels = data ? data.labels.map((l) => labelFor(l, period, locale)) : [];
  const names: Record<MonitoringPeriod, string> = { "24h": t.mon24h, "7d": t.mon7d, "30d": t.mon30d };
  const source = (s: string | null) => (s === "Your sensor" ? t.monSensor : s);

  return (
    <section className="monitoring-section">
      <div className="monitoring-heading">
        <div>
          <span className="eyebrow">{t.monEyebrow}</span>
          <h2>{t.monTitle}</h2>
          <p>{t.monIntro}</p>
        </div>

        <div className="monitoring-controls">
          {fields.length > 1 && (
            <label className="monitoring-field">
              <span>{t.monField}</span>
              <select value={selected ?? ""} onChange={(e) => setFieldId(Number(e.target.value))}>
                {fields.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          <div className="period-selector">
            {PERIODS.map((item) => (
              <button
                key={item}
                type="button"
                className={period === item ? "period-active" : ""}
                onClick={() => setPeriod(item)}
              >
                {names[item]}
              </button>
            ))}
          </div>
        </div>
      </div>

      {fields.length === 0 && <p className="weather-note">{t.monNoField}</p>}
      {fields.length > 0 && !current && <p className="weather-note">{t.monLoading}</p>}
      {current?.failed && <p className="error-message">{t.monError}</p>}

      {data && (
        <div className="charts-grid">
          <Chart title={t.monMoisture} unit="%" values={data.series.soil_moisture.values} labels={labels}
            source={source(data.series.soil_moisture.source)} totalLabel={t.monTotal} noData={t.monNoData} />
          <Chart title={t.monTemp} unit="°C" values={data.series.temperature.values} labels={labels}
            source={source(data.series.temperature.source)} totalLabel={t.monTotal} noData={t.monNoData} />
          <Chart title={t.monHumidity} unit="%" values={data.series.humidity.values} labels={labels}
            source={source(data.series.humidity.source)} totalLabel={t.monTotal} noData={t.monNoData} />
          <Chart title={t.monRain} unit="mm" bars values={data.series.rainfall.values} labels={labels}
            source={source(data.series.rainfall.source)} totalLabel={t.monTotal} noData={t.monNoData} />
        </div>
      )}

      {data && <p className="demo-disclaimer">{t.monNote}</p>}
    </section>
  );
}