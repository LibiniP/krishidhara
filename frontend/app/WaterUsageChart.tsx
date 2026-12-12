"use client";

import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { getAdviceHistory } from "./api";
import type { AdviceHistoryItem } from "./api";
import type { LanguageName } from "./i18n";
import { TEXT } from "./chartText";
import HelpTip from "./HelpTip";

const LOCALES: Record<LanguageName, string> = { English: "en-IN", Hindi: "hi-IN", Kannada: "kn-IN" };
const DAY = 86400000;
const round1 = (n: number) => Math.round(n * 10) / 10;

// Advice timestamps come from the server in UTC. Treat them as UTC even when the "Z" is missing.
const when = (iso: string) => new Date(/[zZ]$|[+-]\d\d:\d\d$/.test(iso) ? iso : iso + "Z");

type Mode = "week" | "month";

// Weekly irrigation history as a chart: water advised vs. water the farmer confirmed applying.
export default function WaterUsageChart({ fieldId, language }: { fieldId?: number; language: LanguageName }) {
  const [items, setItems] = useState<AdviceHistoryItem[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [mode, setMode] = useState<Mode>("week");
  // "Today" is read after the page loads (not while it is being built), so the build stays happy.
  const [todayMs, setTodayMs] = useState<number | null>(null);
  useEffect(() => {
    const d = new Date();
    d.setHours(0, 0, 0, 0);
    setTodayMs(d.getTime());
  }, []);

  useEffect(() => {
    let cancelled = false;
    getAdviceHistory(100)
      .then((h) => !cancelled && (setItems(h.items), setFailed(false)))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [fieldId]);

  const locale = LOCALES[language];
  const mine = (items ?? []).filter((i) => i.created_at && (fieldId === undefined || i.field_id === fieldId));

  // week: 7 daily bars. month: 4 weekly bars (each week starts 7 days after the last).
  const buckets = useMemo(() => {
    const out: { label: string; from: number; to: number; advised: number; applied: number }[] = [];
    if (todayMs === null) return out;
    if (mode === "week") {
      for (let d = 6; d >= 0; d--) {
        const start = todayMs - d * DAY;
        out.push({ label: new Date(start).toLocaleDateString(locale, { weekday: "short" }), from: start, to: start + DAY, advised: 0, applied: 0 });
      }
    } else {
      for (let w = 3; w >= 0; w--) {
        const start = todayMs - (w * 7 + 6) * DAY;
        out.push({ label: new Date(start).toLocaleDateString(locale, { day: "numeric", month: "short" }), from: start, to: start + 7 * DAY, advised: 0, applied: 0 });
      }
    }
    return out;
  }, [todayMs, mode, locale]);
  for (const b of buckets) {
    b.advised = 0;
    b.applied = 0;
  }
  for (const it of mine) {
    const t = when(it.created_at as string).getTime();
    const b = buckets.find((x) => t >= x.from && t < x.to);
    if (!b || !it.irrigation_required) continue;
    b.advised += it.recommended_amount_mm || 0;
    if (it.feedback === "irrigated") b.applied += it.recommended_amount_mm || 0;
  }
  const data = buckets.map((b) => ({ label: b.label, advised: round1(b.advised), applied: round1(b.applied) }));
  const totalAdvised = round1(data.reduce((a, b) => a + b.advised, 0));
  const totalApplied = round1(data.reduce((a, b) => a + b.applied, 0));
  const empty = items !== null && todayMs !== null && totalAdvised === 0 && totalApplied === 0;
  const axis = { fontSize: 11, fill: "#6b7f70" };

  return (
    <div className="chart-card" style={{ marginTop: 16 }}>
      <div className="chart-heading">
        <div>
          <h3>
            {TEXT.waterTitle[language]}
            <HelpTip id="waterUse" language={language} align="right" />
          </h3>
          <span>{TEXT.waterIntro[language]}</span>
        </div>
        <div className="period-selector">
          {(["week", "month"] as Mode[]).map((m) => (
            <button key={m} type="button" className={mode === m ? "period-active" : ""} onClick={() => setMode(m)}>
              {TEXT[m][language]}
            </button>
          ))}
        </div>
      </div>

      {failed && <p className="error-message">{TEXT.waterError[language]}</p>}
      {!failed && (items === null || todayMs === null) && <p className="weather-note">{TEXT.loading[language]}</p>}
      {empty && <p className="weather-note chart-empty">{TEXT.waterEmpty[language]}</p>}

      {items !== null && todayMs !== null && !empty && (
        <>
          <p style={{ margin: "4px 0 6px", fontSize: 14 }}>
            {TEXT.total[language]}: <strong>{totalAdvised} mm</strong> {TEXT.advised[language].toLowerCase()} · <strong>{totalApplied} mm</strong> {TEXT.applied[language].toLowerCase()}
          </p>
          <div role="img" aria-label={`${TEXT.waterTitle[language]}: ${totalAdvised} mm / ${totalApplied} mm`} style={{ width: "100%", height: 220 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
                <CartesianGrid stroke="#E7EDE5" strokeDasharray="4 5" vertical={false} />
                <XAxis dataKey="label" tick={axis} tickLine={false} axisLine={false} />
                <YAxis tick={axis} tickLine={false} axisLine={false} width={38} allowDecimals={false} unit="" />
                <Tooltip formatter={(v, name) => [`${v} mm`, String(name)]} cursor={{ fill: "rgba(55,128,82,0.08)" }} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="advised" name={TEXT.advised[language]} fill="#2f66a8" radius={[4, 4, 0, 0]} maxBarSize={22} isAnimationActive={false} />
                <Bar dataKey="applied" name={TEXT.applied[language]} fill="#378052" radius={[4, 4, 0, 0]} maxBarSize={22} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </>
      )}
    </div>
  );
}
