"use client";

import { useCallback, useEffect, useState } from "react";
import { acknowledgeAlert, checkAlertsNow, downloadFieldReport, getAlerts } from "./api";
import type { AlertItem, AlertSeverity, AlertState, RegisteredField } from "./api";
import { ALERTS_CHANGED_EVENT } from "./AlertControls";
import AlertSpeaker from "./AlertSpeaker";
import type { LanguageName, Strings } from "./i18n";
import HelpTip from "./HelpTip";

type Props = {
  fields: RegisteredField[];
  language: LanguageName;
  t: Strings;
};

const LANG_CODE: Record<LanguageName, "en" | "hi" | "kn"> = { English: "en", Hindi: "hi", Kannada: "kn" };

export default function AlertsPanel({ fields, language, t }: Props) {
  const [fieldId, setFieldId] = useState<number | null>(null);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [days, setDays] = useState(30);
  const [info, setInfo] = useState("");

  useEffect(() => {
    if (!info) return;
    const id = setTimeout(() => setInfo(""), 5000);   // the "Checked" note disappears after 5 seconds
    return () => clearTimeout(id);
  }, [info]);

  const selected = fieldId ?? fields[0]?.id ?? null;
  const code = LANG_CODE[language];

  const load = useCallback(async () => {
    if (selected == null) return;
    try {
      setAlerts(await getAlerts(selected));
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load alerts.");
    }
  }, [selected]);

  useEffect(() => {
    // Loading data from the API after mount is a normal effect.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    load();
  }, [load]);

  useEffect(() => {
    // An automatic check (app opened, tab switched) finished: show the newest alerts.
    window.addEventListener(ALERTS_CHANGED_EVENT, load);
    return () => window.removeEventListener(ALERTS_CHANGED_EVENT, load);
  }, [load]);

  async function run(label: string, fn: () => Promise<void>) {
    setBusy(label);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setBusy(null);
    }
  }

  const checkNow = () =>
    run("check", async () => {
      if (selected == null) return;
      const r = await checkAlertsNow(selected);
      await load();
      setInfo(fill(t.alCheckDone, { n: r.new_alerts.length + r.escalated.length, r: r.resolved }));
      window.dispatchEvent(new Event(ALERTS_CHANGED_EVENT));
    });

  const ack = (id: number) =>
    run("ack", async () => {
      const updated = await acknowledgeAlert(id);
      setAlerts((list) => list.map((a) => (a.id === id ? { ...a, acknowledged_at: updated.acknowledged_at, state: updated.state } : a)));
      window.dispatchEvent(new Event(ALERTS_CHANGED_EVENT));
    });

  const download = (format: "pdf" | "csv") =>
    run(format, async () => {
      if (selected == null) return;
      await downloadFieldReport(selected, format, days);
    });

  const sevLabel = (s: AlertSeverity) => (s === "critical" ? t.alCritical : s === "warning" ? t.alWarning : t.alInfo);
  const stateLabel = (s: AlertState) =>
    s === "resolved" ? t.alStResolved : s === "acknowledged" ? t.alStSeen : s === "notified" ? t.alStNotified : t.alStNew;
  const when = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleString() : "");
  const fill = (tpl: string, vals: Record<string, string | number>) =>
    tpl.replace(/\{(\w+)\}/g, (_, k) => String(vals[k] ?? ""));
  const n0 = (v: number | null | undefined) => (v == null ? "" : Math.round(v));
  const n1 = (v: number | null | undefined) => (v == null ? "" : (Math.round(v * 10) / 10).toString());
  const dur = (h: number) => (h >= 48 ? `${Math.round(h / 24)} ${t.alDays}` : `${Math.round(h)} ${t.alHours}`);

  // The measured facts behind an alert, as short lines. These come straight from the stored readings.
  function evidence(a: AlertItem): string[] {
    const f = a.facts ?? {};
    const L: string[] = [];
    if (a.kind === "sensor_failure") {
      if (f.reason_key === "never") L.push(t.alEvNever);
      if (f.last_reading_at) L.push(fill(t.alEvLast, { time: when(f.last_reading_at), v: n1(f.last_value) }));
      if (f.reason_key === "stale" && f.hours != null) L.push(fill(t.alEvSilent, { dur: dur(f.hours), lim: n0(f.limit_hours) }));
      if (f.reason_key === "flatline") L.push(fill(t.alEvFlat, { v: n1(f.value) }));
      if (f.reason_key === "jump") L.push(fill(t.alEvJump, { prev: n0(f.prev), v: n0(f.value) }));
      if (f.reason_key === "range") L.push(fill(t.alEvRange, { v: n0(f.value) }));
      if (f.sensors?.length) L.push(fill(t.alEvSensors, { ids: f.sensors.join(", ") }));
    } else if (a.kind === "drought_risk" || a.kind === "over_watering") {
      if (f.moisture != null) L.push(fill(t.alEvMoist, { v: n0(f.moisture), lim: n0(f.limit) }));
      if (a.kind === "drought_risk" && f.rain_next != null) {
        L.push(fill(t.alEvRainNext, { v: n1(f.rain_next) }) + " · " + fill(t.alEvRainLimit, { lim: n0(f.rain_limit) }));
      }
      if (a.kind === "over_watering") {
        if (f.rain_past != null) L.push(fill(t.alEvRainPast, { v: n1(f.rain_past) }));
        if (f.rain_next != null) L.push(fill(t.alEvRainNext, { v: n1(f.rain_next) }));
      }
    } else if (a.kind === "ml_water_stress") {
      if (f.probability != null) L.push(fill(t.alEvMl, { p: n0(f.probability * 100), lim: n0((f.prob_limit ?? 0) * 100) }));
      if (f.amount_mm) L.push(fill(t.alEvMlAmount, { mm: n0(f.amount_mm) }));
      if (f.moisture != null) L.push(fill(t.alEvMoistNow, { v: n0(f.moisture) }));
      if (f.rain_next != null) L.push(fill(t.alEvRainNext, { v: n1(f.rain_next) }));
      if (f.air_temperature != null) L.push(fill(t.alEvTemp, { v: n0(f.air_temperature) }));
    }
    return L;
  }

  function renderAlert(a: AlertItem) {
    const text = a.texts[code] ?? a.texts.en ?? { title: a.title, message: a.message };
    const ev = evidence(a);
    const resolved = a.state === "resolved";
    const seen = !!a.acknowledged_at && !resolved;   // farmer pressed "Got it": the card is shown dimmed and short
    return (
      <li key={a.id} className={`alert-item alert-${a.severity}${a.acknowledged_at ? " alert-seen" : ""}${resolved ? " alert-gone" : ""}`}>
        <div className="alert-top">
          <span className={`alert-sev sev-${a.severity}`}>{sevLabel(a.severity)}</span>
          <span className={`alert-state st-${a.state}`}>{stateLabel(a.state)}</span>
          <span className="alert-source">{a.source === "ml" ? t.alMl : t.alRule}</span>
          <time>{when(a.created_at)}</time>
        </div>
        <strong>{text.title}</strong>
        <p>{text.message}</p>

        {text.action && !resolved && !seen && (
          <div className="alert-sect alert-todo">
            <h4>{t.alWhat}</h4>
            <p>{text.action}</p>
          </div>
        )}

        {ev.length > 0 && !seen && (
          <div className="alert-sect">
            <h4>{t.alWhy}</h4>
            <ul className="alert-ev">
              {ev.map((line, i) => (
                <li key={i}>{line}</li>
              ))}
            </ul>
          </div>
        )}


        {!resolved && (
          <AlertSpeaker
            text={[text.title, text.message, text.action].filter(Boolean).join(". ")}
            language={text.by === "english" ? "English" : language}
            t={t}
          />
        )}

        <div className="alert-foot">
          <span className="alerts-muted">
            {resolved ? fill(t.alGoneAt, { time: when(a.resolved_at) }) : a.last_checked_at ? fill(t.alCheckedAt, { time: when(a.last_checked_at) }) : ""}
          </span>
          {!resolved &&
            (a.acknowledged_at ? (
              <span className="alert-seen-tag" title={t.alSeenNote}>{t.alStSeen} ✓</span>
            ) : (
              <button type="button" className="text-button" onClick={() => ack(a.id)} disabled={busy !== null}>
                {t.alAck}
              </button>
            ))}
        </div>
        {seen && <p className="alerts-muted">{t.alSeenNote}</p>}
      </li>
    );
  }

  const active = alerts.filter((a) => a.state !== "resolved" && !a.acknowledged_at);   // needs the farmer's attention
  const seenOpen = alerts.filter((a) => a.state !== "resolved" && !!a.acknowledged_at); // "Got it" pressed, problem not fixed yet
  const gone = alerts.filter((a) => a.state === "resolved");

  if (fields.length === 0) return null;

  return (
    <section className="farm-details-card alerts-card">
      <div className="alerts-head">
        <div>
          <span className="eyebrow">{t.alEyebrow}</span>
          <h2>{t.alTitle}<HelpTip id="alertLevels" language={language} align="right" /></h2>
          <p>{t.alIntro}</p>
        </div>
      </div>

      <div className="alerts-bar">
        <label>
          {t.field}
          <select value={selected ?? ""} onChange={(e) => setFieldId(Number(e.target.value))}>
            {fields.map((f) => (
              <option key={f.id} value={f.id}>
                {f.name} · {f.crop_type}
              </option>
            ))}
          </select>
        </label>
        <button type="button" className="primary-button" onClick={checkNow} disabled={busy !== null}>
          {busy === "check" ? t.alChecking : t.alCheckNow}
        </button>
      </div>

      {error && <p className="error-message">{error}</p>}

      {info && <p className="success-message">{info}</p>}
      <p className="alerts-muted">{t.alNoAuto}</p>

      {/* ALERT LIST */}
      <h3 className="alert-group">{t.alActiveList}</h3>
      {active.length === 0 ? <p className="alerts-empty">{t.alNoActive}</p> : <ul className="alert-list">{active.map(renderAlert)}</ul>}

      {seenOpen.length > 0 && (
        <details className="alert-gone-box">
          <summary>
            {t.alSeenList} ({seenOpen.length})
          </summary>
          <ul className="alert-list">{seenOpen.map(renderAlert)}</ul>
        </details>
      )}

      {gone.length > 0 && (
        <details className="alert-gone-box">
          <summary>
            {t.alResolvedList} ({gone.length})
          </summary>
          <ul className="alert-list">{gone.map(renderAlert)}</ul>
        </details>
      )}

      {/* REPORT */}
      <div className="alerts-box">
        <h3>{t.alReport}</h3>
        <p className="alerts-muted">{t.alReportIntro}</p>
        <div className="alerts-actions">
          <label className="alerts-days">
            {t.alReportDays}
            <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
              {[7, 30, 90, 365].map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </label>
          <button type="button" className="primary-button" onClick={() => download("pdf")} disabled={busy !== null}>
            {busy === "pdf" ? t.alDownloading : t.alPdf}
          </button>
          <button type="button" className="text-button" onClick={() => download("csv")} disabled={busy !== null}>
            {busy === "csv" ? t.alDownloading : t.alCsv}
          </button>
        </div>
        <p className="alerts-muted">{t.alReportNote}</p>
      </div>
    </section>
  );
}
