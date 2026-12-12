"use client";

import { useEffect, useState } from "react";
import { getFieldMonitoring } from "./api";
import type { FieldMonitoring, MonitoringPeriod, RegisteredField } from "./api";
import { translations } from "./i18n";
import type { LanguageName, Strings } from "./i18n";
import { useTranslatedMap } from "./useSarvam";
import MetricChart from "./MetricChart";
import HelpTip from "./HelpTip";
import FieldStatusCards from "./FieldStatusCards";
import WaterUsageChart from "./WaterUsageChart";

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

      <FieldStatusCards fields={fields} language={language} />
      {fields.length === 0 && <p className="weather-note">{t.monNoField}</p>}
      {fields.length > 0 && !current && <p className="weather-note">{t.monLoading}</p>}
      {current?.failed && <p className="error-message">{t.monError}</p>}

      {data && (
        <div className="charts-grid">
          <MetricChart help={<HelpTip id="chartMoisture" language={language} align="right" />} title={t.monMoisture} unit="%" values={data.series.soil_moisture.values} labels={labels}
            source={source(data.series.soil_moisture.source)} totalLabel={t.monTotal} noData={t.monNoData} />
          <MetricChart help={<HelpTip id="chartTemp" language={language} align="right" />} title={t.monTemp} unit="°C" values={data.series.temperature.values} labels={labels}
            source={source(data.series.temperature.source)} totalLabel={t.monTotal} noData={t.monNoData} />
          <MetricChart help={<HelpTip id="chartHumidity" language={language} align="right" />} title={t.monHumidity} unit="%" values={data.series.humidity.values} labels={labels}
            source={source(data.series.humidity.source)} totalLabel={t.monTotal} noData={t.monNoData} />
          <MetricChart help={<HelpTip id="chartRain" language={language} align="right" />} title={t.monRain} unit="mm" bars values={data.series.rainfall.values} labels={labels}
            source={source(data.series.rainfall.source)} totalLabel={t.monTotal} noData={t.monNoData} />
        </div>
      )}

      {fields.length > 0 && <WaterUsageChart fieldId={selected} language={language} />}
      {data && <p className="demo-disclaimer">{t.monNote}</p>}
    </section>
  );
}