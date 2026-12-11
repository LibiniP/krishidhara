"use client";

import { useId, useMemo, useState } from "react";
import type { Strings } from "./i18n";

// ---------------------------------------------------------------
// FieldPatchwork: farmland seen from above, drawn as SVG.
// The land is split into parcels. Each parcel is a crop with its own colour and furrows,
// and a canal runs through. Output is deterministic for a given seed.
// ---------------------------------------------------------------

type Style = { base: string; stripe: string };

const STYLES: Record<string, Style> = {
  rice: { base: "#8db554", stripe: "#76a043" },
  paddyWater: { base: "#94bcd8", stripe: "#7eaacb" },
  wheat: { base: "#e2bb4d", stripe: "#cb9f2e" },
  mustard: { base: "#f1c61c", stripe: "#d9ab10" },
  cane: { base: "#4f7e3d", stripe: "#3b6a2e" },
  cotton: { base: "#efe9da", stripe: "#d8cfb7" },
  chilli: { base: "#c6573b", stripe: "#a94529" },
  soil: { base: "#9c6b47", stripe: "#805636" },
  maize: { base: "#a9c45c", stripe: "#8fa944" },
};
const ALL = Object.keys(STYLES);

// Which parcels dominate for each crop the farmer grows.
const CROP_MIX: Record<string, string[]> = {
  Rice: ["rice", "paddyWater"],
  Wheat: ["wheat", "mustard"],
  Maize: ["maize", "rice"],
  Sugarcane: ["cane", "rice"],
  Cotton: ["cotton", "soil"],
  Vegetables: ["chilli", "rice", "maize"],
  Fruits: ["cane", "mustard", "rice"],
};

function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

type Parcel = { x: number; y: number; w: number; h: number; style: string; angle: number };

function build(width: number, height: number, depth: number, seed: number, crop?: string) {
  const rand = rng(seed);
  const mix = (crop && CROP_MIX[crop]) || null;
  const parcels: Parcel[] = [];

  const split = (x: number, y: number, w: number, h: number, d: number) => {
    if (d === 0 || w < 46 || h < 46) {
      const dominant = mix && rand() < 0.62;
      const pool = dominant ? mix! : ALL;
      const style = pool[Math.floor(rand() * pool.length)];
      const angle = rand() < 0.5 ? 0 : rand() < 0.5 ? 90 : rand() < 0.5 ? 18 : -24;
      parcels.push({ x, y, w, h, style, angle });
      return;
    }
    const vertical = w / h > 1 ? rand() < 0.8 : rand() < 0.25;
    const ratio = 0.34 + rand() * 0.32;
    if (vertical) {
      split(x, y, w * ratio, h, d - 1);
      split(x + w * ratio, y, w * (1 - ratio), h, d - 1);
    } else {
      split(x, y, w, h * ratio, d - 1);
      split(x, y + h * ratio, w, h * (1 - ratio), d - 1);
    }
  };
  split(0, 0, width, height, depth);

  // canal: a gently bending line crossing the whole picture
  const cy = height * (0.55 + rand() * 0.25);
  const pts = Array.from({ length: 5 }, (_, i) => [
    (width / 4) * i,
    cy + (rand() - 0.5) * height * 0.22,
  ]);
  // Quadratic segments joined with "T" keep the bends smooth.
  let canal = `M ${pts[0][0]} ${pts[0][1]} Q ${(pts[0][0] + pts[1][0]) / 2} ${pts[0][1] + (rand() - 0.5) * 60} ${pts[1][0]} ${pts[1][1]}`;
  for (let i = 2; i < pts.length; i++) {
    canal += ` T ${pts[i][0]} ${pts[i][1]}`;
  }

  const trees = Array.from({ length: Math.round(width / 70) }, () => ({
    x: rand() * width,
    y: rand() * height,
    r: 4 + rand() * 5,
  }));

  return { parcels, canal, trees };
}

type PatchworkProps = {
  className?: string;
  width?: number;
  height?: number;
  depth?: number;
  seed?: number;
  crop?: string;
  // Interactive mode (login page): plots can be tapped to "water" them.
  wet?: number[];
  onToggle?: (index: number) => void;
};

export function FieldPatchwork({
  className,
  width = 640,
  height = 360,
  depth = 5,
  seed = 1,
  crop,
  wet,
  onToggle,
}: PatchworkProps) {
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
  const { parcels, canal, trees } = useMemo(
    () => build(width, height, depth, seed, crop),
    [width, height, depth, seed, crop]
  );

  const used = Array.from(new Set(parcels.map((p) => `${p.style}|${p.angle}`)));

  return (
    <svg
      className={className}
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="xMidYMid slice"
      {...(onToggle
        ? { role: "group", "aria-label": "Farm plots" }
        : { "aria-hidden": true })}
      focusable="false"
    >
      <defs>
        <pattern
          id={`${uid}-water`}
          width="9"
          height="9"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(90)"
        >
          <rect width="9" height="9" fill="#5f9bd5" />
          <rect width="9" height="2.4" fill="#4a86c4" />
        </pattern>
        {used.map((key) => {
          const [style, angle] = key.split("|");
          const s = STYLES[style];
          return (
            <pattern
              key={key}
              id={`${uid}-${style}-${angle}`}
              width="9"
              height="9"
              patternUnits="userSpaceOnUse"
              patternTransform={`rotate(${angle})`}
            >
              <rect width="9" height="9" fill={s.base} />
              <rect width="9" height="2.4" fill={s.stripe} />
            </pattern>
          );
        })}
      </defs>

      <rect width={width} height={height} style={{ fill: "var(--paper-deep, #dfe8e6)" }} />

      {parcels.map((p, i) => {
        const geometry = {
          x: p.x + 1.5,
          y: p.y + 1.5,
          width: Math.max(p.w - 3, 1),
          height: Math.max(p.h - 3, 1),
          rx: 3,
        };
        const isWet = !!wet?.includes(i);
        const cx = p.x + p.w / 2;
        const cy = p.y + p.h / 2;
        const room = Math.min(p.w, p.h);

        const rect = (
          <rect
            {...geometry}
            className="parcel"
            style={{ animationDelay: `${i * 28}ms`, stroke: "var(--paper, #f3f6f4)" }}
            fill={`url(#${uid}-${p.style}-${p.angle})`}
            strokeWidth="2.5"
          />
        );

        if (!onToggle) return <g key={i}>{rect}</g>;

        return (
          <g
            key={i}
            className="plot"
            role="button"
            tabIndex={0}
            aria-pressed={isWet}
            aria-label={`Plot ${i + 1}`}
            onClick={() => onToggle(i)}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onToggle(i);
              }
            }}
          >
            {rect}
            <rect
              {...geometry}
              className={`parcel-water${isWet ? " is-wet" : ""}`}
              fill={`url(#${uid}-water)`}
            />
            {isWet && room >= 40 && (
              <>
                <circle className="ripple" cx={cx} cy={cy} r={Math.min(room / 2 - 4, 26)} />
                <path
                  className="plot-drop"
                  transform={`translate(${cx} ${cy}) scale(0.9)`}
                  d="M0 -12c6 7 10 11 10 16a10 10 0 0 1-20 0c0-5 4-9 10-16z"
                />
              </>
            )}
          </g>
        );
      })}

      <path d={canal} fill="none" stroke="#2f66a8" strokeWidth="9" strokeLinecap="round" />
      <path d={canal} fill="none" stroke="#6fa3da" strokeWidth="4" strokeLinecap="round" />

      {trees.map((t, i) => (
        <g key={i}>
          <circle cx={t.x + 1.5} cy={t.y + 2} r={t.r} fill="#1d3d1c" opacity="0.28" />
          <circle cx={t.x} cy={t.y} r={t.r} fill="#2f5d2a" />
          <circle cx={t.x - t.r * 0.3} cy={t.y - t.r * 0.3} r={t.r * 0.45} fill="#4a8240" />
        </g>
      ))}
    </svg>
  );
}

// ---------------------------------------------------------------
// InteractiveField: the login-page picture. Tap a plot to water it.
// ---------------------------------------------------------------

const WATER_GOAL = 6;

export function InteractiveField({ t, seed = 29 }: { t: Strings; seed?: number }) {
  const [wet, setWet] = useState<number[]>([]);

  const toggle = (index: number) =>
    setWet((current) =>
      current.includes(index) ? current.filter((i) => i !== index) : [...current, index]
    );

  return (
    <>
      <FieldPatchwork
        className="auth-art-svg"
        width={640}
        height={900}
        depth={6}
        seed={seed}
        wet={wet}
        onToggle={toggle}
      />

      <div className="land-caption" aria-live="polite">
        <strong>{wet.length >= WATER_GOAL ? t.waterDone : t.artTitle}</strong>
        <span>
          {wet.length === 0 ? t.tapToWater : `${wet.length} ${t.plotsWatered}`}
        </span>
        {wet.length > 0 && (
          <button type="button" className="land-reset" onClick={() => setWet([])}>
            {t.resetPlots}
          </button>
        )}
      </div>
    </>
  );
}

// ---------------------------------------------------------------
// BrandMark: the KrishiDhara logo (a water drop over three crop rows).
// ---------------------------------------------------------------

export function BrandMark() {
  return (
    <svg className="brand-mark" viewBox="0 0 32 32" aria-hidden="true" focusable="false">
      <rect width="32" height="32" rx="9" fill="#16283c" />
      <path
        d="M16 5.5c4.4 5.2 7.2 8.6 7.2 12a7.2 7.2 0 0 1-14.4 0c0-3.4 2.8-6.8 7.2-12z"
        fill="#f2b705"
      />
      <path
        d="M5 25.5c3.4-2 5.6-2 8 0s4.6 2 8 0 4.2-1.5 6-.5"
        fill="none"
        stroke="#7fc0e3"
        strokeWidth="2"
        strokeLinecap="round"
      />
    </svg>
  );
}

// ---------------------------------------------------------------
// SoilGauge: soil-moisture reading as a cross-section of damp soil.
// Zones follow the usual rule of thumb: below 20% dry, 20 to 40% good, above 40% wet.
// ---------------------------------------------------------------

export function SoilGauge({
  value,
  labels = { dry: "Dry", good: "Good", wet: "Wet" },
}: {
  value: number;
  labels?: { dry: string; good: string; wet: string };
}) {
  const clamped = Math.max(0, Math.min(value, 60));
  const zone = value < 20 ? "dry" : value <= 40 ? "good" : "wet";

  return (
    <div className={`soil-gauge soil-${zone}`} role="img" aria-label={`Soil moisture ${value}%`}>
      <div className="soil-gauge-track">
        <div className="soil-gauge-water" style={{ width: `${(clamped / 60) * 100}%` }} />
        <i style={{ left: "33.3%" }} />
        <i style={{ left: "66.6%" }} />
      </div>
      <div className="soil-gauge-scale">
        <span>{labels.dry}</span>
        <span>{labels.good}</span>
        <span>{labels.wet}</span>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------
// Small line icons for the feature cards.
// ---------------------------------------------------------------

const iconProps = {
  width: 28,
  height: 28,
  viewBox: "0 0 32 32",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 2,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
  "aria-hidden": true,
};

export function SoilIcon() {
  return (
    <svg {...iconProps}>
      <path d="M4 10h24M4 17h24M4 24h24" />
      <path d="M16 3v7M13 7l3 3 3-3" />
    </svg>
  );
}

export function CloudRainIcon() {
  return (
    <svg {...iconProps}>
      <path d="M9 19a5 5 0 0 1-.5-9.97A7 7 0 0 1 22 8.5 5 5 0 0 1 23 19" />
      <path d="M11 23l-1.5 4M17 23l-1.5 4M23 23l-1.5 4" />
    </svg>
  );
}

export function CanalIcon() {
  return (
    <svg {...iconProps}>
      <path d="M16 3c4 5 7 8.5 7 12a7 7 0 0 1-14 0c0-3.5 3-7 7-12z" />
      <path d="M3 28c3-2.5 5-2.5 8 0s5 2.5 8 0 5-2.5 8 0" />
    </svg>
  );
}