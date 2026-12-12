"use client";

import { useEffect, useState } from "react";
import { getFieldMonitoring } from "./api";
import type { RegisteredField } from "./api";
import type { LanguageName } from "./i18n";
import { TEXT } from "./chartText";
import HelpTip from "./HelpTip";

// Simple guide that matches the alert defaults: below 25 % is dry, above 85 % is too wet.
const DRY = 25;
const WATCH = 40;
const WET = 85;

type Level = "red" | "yellow" | "green" | "grey";
type Row = { id: number; name: string; crop?: string; value: number | null; source: string | null };

function levelOf(v: number | null): { level: Level; key: "dry" | "watch" | "good" | "wet" | "none" } {
  if (v === null) return { level: "grey", key: "none" };
  if (v < DRY) return { level: "red", key: "dry" };
  if (v > WET) return { level: "red", key: "wet" };
  if (v < WATCH) return { level: "yellow", key: "watch" };
  return { level: "green", key: "good" };
}

const COLORS: Record<Level, { bg: string; edge: string; ink: string }> = {
  green: { bg: "#E4F3E6", edge: "#378052", ink: "#1f5a35" },
  yellow: { bg: "#FFF4D6", edge: "#D9A100", ink: "#7a5a00" },
  red: { bg: "#FDE4E1", edge: "#C8392B", ink: "#8f2118" },
  grey: { bg: "#EEF1EE", edge: "#9AA79D", ink: "#56635a" },
};

// One big colour-coded card per field: green, yellow or red by the latest soil moisture.
export default function FieldStatusCards({ fields, language }: { fields: RegisteredField[]; language: LanguageName }) {
  const [rows, setRows] = useState<Row[] | null>(null);
  const ids = fields.map((f) => f.id).join(",");

  useEffect(() => {
    let cancelled = false;
    Promise.all(
      fields.map(async (f): Promise<Row> => {
        try {
          const m = await getFieldMonitoring(f.id, "24h");
          const vals = m.series.soil_moisture.values;
          let last: number | null = null;
          for (let i = vals.length - 1; i >= 0; i--) {
            if (vals[i] !== null) { last = vals[i] as number; break; }
          }
          return { id: f.id, name: f.name, crop: f.crop_type, value: last, source: m.series.soil_moisture.source };
        } catch {
          return { id: f.id, name: f.name, crop: f.crop_type, value: null, source: null };
        }
      })
    ).then((r) => !cancelled && setRows(r));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ids]);

  if (fields.length === 0) return null;

  return (
    <div className="status-cards" style={{ margin: "14px 0 18px" }}>
      <h3 style={{ margin: "0 0 10px", fontSize: "1.05rem" }}>
        {TEXT.statusTitle[language]}
        <HelpTip id="statusCards" language={language} align="right" />
      </h3>
      {!rows ? (
        <p className="weather-note">{TEXT.loading[language]}</p>
      ) : (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 12 }}>
          {rows.map((r) => {
            const { level, key } = levelOf(r.value);
            const c = COLORS[level];
            return (
              <div
                key={r.id}
                role="group"
                aria-label={`${r.name}: ${TEXT[key][language]}`}
                style={{ background: c.bg, borderLeft: `8px solid ${c.edge}`, borderRadius: 14, padding: "14px 16px", minHeight: 108 }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 8, color: c.ink, fontWeight: 700 }}>
                  <span aria-hidden="true" style={{ width: 14, height: 14, borderRadius: "50%", background: c.edge, flex: "none" }} />
                  <span style={{ overflowWrap: "anywhere" }}>{r.name}</span>
                </div>
                {r.crop && <div style={{ fontSize: 13, color: "#56635a", margin: "2px 0 6px 22px" }}>{r.crop}</div>}
                <div style={{ display: "flex", alignItems: "baseline", gap: 8, margin: "4px 0 4px 22px" }}>
                  <strong style={{ fontSize: 28, color: c.ink }}>{r.value === null ? "—" : `${Math.round(r.value)}%`}</strong>
                  <span style={{ fontSize: 13, color: "#56635a" }}>{TEXT.moisture[language]}</span>
                </div>
                <div style={{ marginLeft: 22, fontWeight: 600, color: c.ink }}>{TEXT[key][language]}</div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
