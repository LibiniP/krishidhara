"use client";

import type { ReactNode } from "react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

type Props = {
  title: string;
  unit: string;
  values: (number | null)[];
  labels: string[];
  bars?: boolean;
  source: string | null;
  totalLabel: string;
  noData: string;
  help?: ReactNode; // optional (?) button shown next to the title
};

const GREEN = "#378052";
const BLUE = "#2f66a8";
const round1 = (n: number) => Math.round(n * 10) / 10;

// One colour-coded chart card, drawn with Recharts. A missing reading leaves a gap in the line.
export default function MetricChart({ title, unit, values, labels, bars = false, source, totalLabel, noData, help }: Props) {
  const real = values.filter((v): v is number => v !== null);
  const hasData = real.length > 0;
  const data = values.map((v, i) => ({ label: labels[i] ?? "", value: v }));

  let domain: [number, number] = [0, 1];
  if (hasData) {
    if (bars) {
      domain = [0, round1(Math.max(...real, 1) * 1.2)];
    } else {
      const lo = Math.min(...real);
      const hi = Math.max(...real);
      const span = Math.max(hi - lo, 2);
      domain = [round1(lo - span * 0.2), round1(hi + span * 0.2)];
    }
  }

  const headline = !hasData ? "—" : bars ? `${round1(real.reduce((a, b) => a + b, 0))}${unit}` : `${round1(real[real.length - 1])}${unit}`;
  const many = values.length > 12;
  const axis = { fontSize: 11, fill: "#6b7f70" };

  return (
    <div className="chart-card">
      <div className="chart-heading">
        <div>
          <h3>
            {title}
            {help}
          </h3>
          <span>
            {bars ? `${totalLabel} · ` : ""}
            {unit}
            {source ? ` · ${source}` : ""}
          </span>
        </div>
        <strong>{headline}</strong>
      </div>

      {hasData ? (
        <div role="img" aria-label={`${title} ${headline}`} style={{ width: "100%", height: 190 }}>
          <ResponsiveContainer width="100%" height="100%">
            {bars ? (
              <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
                <CartesianGrid stroke="#E7EDE5" strokeDasharray="4 5" vertical={false} />
                <XAxis dataKey="label" tick={axis} tickLine={false} axisLine={false} interval="preserveStartEnd" minTickGap={18} />
                <YAxis tick={axis} tickLine={false} axisLine={false} domain={domain} width={38} />
                <Tooltip formatter={(v) => [`${v} ${unit}`, title]} cursor={{ fill: "rgba(47,102,168,0.08)" }} />
                <Bar dataKey="value" fill={BLUE} fillOpacity={0.85} radius={[4, 4, 0, 0]} maxBarSize={26} isAnimationActive={false} />
              </BarChart>
            ) : (
              <AreaChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
                <CartesianGrid stroke="#E7EDE5" strokeDasharray="4 5" vertical={false} />
                <XAxis dataKey="label" tick={axis} tickLine={false} axisLine={false} interval="preserveStartEnd" minTickGap={18} />
                <YAxis tick={axis} tickLine={false} axisLine={false} domain={domain} width={38} />
                <Tooltip formatter={(v) => [`${v} ${unit}`, title]} />
                <Area
                  type="monotone"
                  dataKey="value"
                  stroke={GREEN}
                  strokeWidth={3.5}
                  fill="#DCEBDD"
                  fillOpacity={0.65}
                  connectNulls={false}
                  dot={{ r: many ? 2.5 : 4, fill: GREEN, stroke: "#fff", strokeWidth: many ? 1 : 2 }}
                  activeDot={{ r: 6 }}
                  isAnimationActive={false}
                />
              </AreaChart>
            )}
          </ResponsiveContainer>
        </div>
      ) : (
        <p className="weather-note chart-empty">{noData}</p>
      )}
    </div>
  );
}
