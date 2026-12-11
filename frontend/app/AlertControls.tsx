"use client";

import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import {
  acknowledgeAlert,
  checkAllAlerts,
  getTemplateInfo,
  previewTemplates,
  getAlertSettings,
  getAlerts,
  getPushPublicKey,
  saveAlertSettings,
  sendTestAlert,
  subscribePush,
  unsubscribePush,
} from "./api";
import { TAB_CHANGED_EVENT } from "./BottomNav";
import type { TemplateInfo, TemplatePreview } from "./api";
import type { AlertItem, AlertSettings, AlertSeverity, RegisteredField } from "./api";
import type { LanguageName, Strings } from "./i18n";

type Props = {
  fields: RegisteredField[];
  language: LanguageName;
  t: Strings;
  onViewAll?: () => void;   // "View all alerts" opens the Alerts tab
};

const LANG_CODE: Record<LanguageName, "en" | "hi" | "kn"> = { English: "en", Hindi: "hi", Kannada: "kn" };

type Form = Omit<AlertSettings, "field_id" | "channels_available">;

type TplKey = "sms_template" | "email_subject_template" | "email_intro" | "email_signature";
const TPL_KEYS: TplKey[] = ["sms_template", "email_subject_template", "email_intro", "email_signature"];

export const ALERTS_CHANGED_EVENT = "krishidhara:alerts-changed";

function urlBase64ToUint8Array(base64: string) {
  const padding = "=".repeat((4 - (base64.length % 4)) % 4);
  const raw = atob((base64 + padding).replace(/-/g, "+").replace(/_/g, "/"));
  const out = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

function toForm(s: AlertSettings): Form {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const { field_id, channels_available, ...rest } = s;
  return rest;
}

/** Bell (notifications on/off for this device) and gear (alert settings) for the top bar. */
export default function AlertControls({ fields, language, t, onViewAll }: Props) {
  const [open, setOpen] = useState(false);
  const [portalTarget, setPortalTarget] = useState<Element | null>(null);

  const [pushOn, setPushOn] = useState(false);
  const [pushSupported, setPushSupported] = useState(true);
  const [latest, setLatest] = useState<AlertItem[]>([]);
  const [bellOpen, setBellOpen] = useState(false);

  const [fieldId, setFieldId] = useState<number | null>(null);
  const [settings, setSettings] = useState<AlertSettings | null>(null);
  const [form, setForm] = useState<Form | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [tplInfo, setTplInfo] = useState<TemplateInfo | null>(null);
  const [preview, setPreview] = useState<TemplatePreview | null>(null);
  const [tplField, setTplField] = useState<TplKey>("sms_template");

  const selected = fieldId ?? fields[0]?.id ?? null;

  // ----- is this browser already subscribed? -----
  useEffect(() => {
    if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setPushSupported(false);
      return;
    }
    navigator.serviceWorker.ready
      .then((reg) => reg.pushManager.getSubscription())
      .then((sub) => setPushOn(!!sub))
      .catch(() => undefined);
  }, []);

  // ----- number of alerts you have not marked "Got it" -----
  const refreshUnread = useCallback(async () => {
    try {
      const list = await getAlerts();
      const open = list.filter((a) => !a.acknowledged_at && !a.resolved_at);
      setLatest(open.slice(0, 2));   // the two newest alerts you have not seen
    } catch {
      // not logged in yet or backend down: nothing to show
    }
  }, []);

  // Automatic check: when the app is opened or refreshed, and when a tab is switched.
  // There is no timer; it runs only on these actions, at most once a minute.
  useEffect(() => {
    if (fields.length === 0) return;
    let last = 0;
    const run = async () => {
      if (Date.now() - last < 60000) return;
      last = Date.now();
      try {
        await checkAllAlerts();
        window.dispatchEvent(new Event(ALERTS_CHANGED_EVENT));
      } catch {
        // offline or not logged in: nothing to do
      }
    };
    run();
    window.addEventListener(TAB_CHANGED_EVENT, run);
    return () => window.removeEventListener(TAB_CHANGED_EVENT, run);
  }, [fields.length]);

  useEffect(() => {
    // Loading data from the API after mount is a normal effect.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    refreshUnread();
    const timer = window.setInterval(refreshUnread, 60000);
    window.addEventListener(ALERTS_CHANGED_EVENT, refreshUnread);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener(ALERTS_CHANGED_EVENT, refreshUnread);
    };
  }, [refreshUnread]);

  // ----- settings of the chosen field, loaded when the window is open -----
  const loadSettings = useCallback(async () => {
    if (selected == null) return;
    try {
      const s = await getAlertSettings(selected);
      setSettings(s);
      setForm(toForm(s));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load settings.");
    }
  }, [selected]);

  useEffect(() => {
    if (open) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      loadSettings();
    }
  }, [open, loadSettings]);

  // close with the Escape key
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  function openSettings() {
    setPortalTarget(document.querySelector(".dashboard-page"));
    setNote("");
    setOpen(true);
  }

  async function run(label: string, fn: () => Promise<void>) {
    setBusy(label);
    setError("");
    setNote("");
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setBusy(null);
    }
  }

  async function turnOn() {
    const permission = await Notification.requestPermission();
    if (permission !== "granted") throw new Error(t.alPushBlocked);
    const key = await getPushPublicKey();
    if (!key) throw new Error(t.alPushNoServer);
    const reg = await navigator.serviceWorker.ready;
    const existing = await reg.pushManager.getSubscription();
    const sub =
      existing ??
      (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlBase64ToUint8Array(key) }));
    await subscribePush(sub.toJSON());
    setPushOn(true);
  }

  async function turnOff() {
    const reg = await navigator.serviceWorker.ready;
    const sub = await reg.pushManager.getSubscription();
    if (sub) {
      await unsubscribePush(sub.toJSON());
      await sub.unsubscribe();
    }
    setPushOn(false);
  }

  // The switch inside the bell window turns notifications on or off for this device.
  async function toggleDevicePush() {
    if (!pushSupported) {
      setError(t.alPushUnsupported);
      setBellOpen(false);
      openSettings();
      return;
    }
    setBusy("push");
    setError("");
    try {
      if (pushOn) await turnOff();
      else await turnOn();
    } catch (e) {
      // show the reason (blocked, no server keys...) inside the settings window
      setError(e instanceof Error ? e.message : "Something went wrong.");
      setBellOpen(false);
      openSettings();
    } finally {
      setBusy(null);
    }
  }

  async function gotIt(id: number) {
    try {
      await acknowledgeAlert(id);
    } catch {
      // ignore: the list is refreshed below either way
    }
    window.dispatchEvent(new Event(ALERTS_CHANGED_EVENT));
  }

  // close the bell window with Escape or a click outside it
  useEffect(() => {
    if (!bellOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setBellOpen(false);
    const onClick = (e: MouseEvent) => {
      if (!(e.target as Element).closest(".bell-wrap")) setBellOpen(false);
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("mousedown", onClick);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("mousedown", onClick);
    };
  }, [bellOpen]);

  const test = (channel: "push" | "sms" | "email") =>
    run(`test-${channel}`, async () => {
      if (selected == null) return;
      const r = await sendTestAlert(selected, channel);
      setNote(`${t.alTestDone} (${channel}): ${r.status} - ${r.detail}`);
    });

  // word list + standard wording for the message-wording boxes (loaded once, when the settings window is used)
  useEffect(() => {
    if (!open || tplInfo) return;
    getTemplateInfo().then(setTplInfo).catch(() => {});
  }, [open, tplInfo]);

  const addWord = (word: string) => {
    if (!form) return;
    const cur = form[tplField] ?? "";
    setForm({ ...form, [tplField]: cur + (cur && !cur.endsWith(" ") && !cur.endsWith("\n") ? " " : "") + `{${word}}` });
    setPreview(null);
  };

  const showPreview = () =>
    run("preview", async () => {
      if (selected == null || !form) return;
      setPreview(
        await previewTemplates(selected, {
          sms_template: form.sms_template || null,
          email_subject_template: form.email_subject_template || null,
          email_intro: form.email_intro || null,
          email_signature: form.email_signature || null,
          language: form.language,
        })
      );
    });

  const resetWording = () => {
    if (!form) return;
    setForm({ ...form, sms_template: null, email_subject_template: null, email_intro: null, email_signature: null });
    setPreview(null);
  };

  const save = () =>
    run("save", async () => {
      if (selected == null || !form) return;
      const s = await saveAlertSettings(selected, form);
      setSettings(s);
      setForm(toForm(s));
      setNote(t.alSaved);
    });

  function num<K extends keyof Form>(key: K, label: string, step = 1) {
    if (!form) return null;
    return (
      <label>
        {label}
        <input
          type="number"
          step={step}
          value={form[key] as number}
          onChange={(e) => setForm({ ...form, [key]: Number(e.target.value) })}
        />
      </label>
    );
  }

  const chLabel = (c: string) => (c === "push" ? t.alPush : c === "sms" ? t.alSms : t.alEmail);
  const avail = settings?.channels_available;
  const bellLabel = t.alBellTitle;
  const code = LANG_CODE[language];

  const modal = open && portalTarget && (
    <div className="alert-modal-backdrop" onClick={() => setOpen(false)}>
      <div className="alert-modal" role="dialog" aria-modal="true" aria-label={t.alSettingsBtn} onClick={(e) => e.stopPropagation()}>
        <div className="alert-modal-head">
          <h2>{t.alSettingsBtn}</h2>
          <button type="button" className="alert-modal-close" onClick={() => setOpen(false)} aria-label={t.alClose}>
            ✕
          </button>
        </div>

        {error && <p className="error-message">{error}</p>}
        {note && <p className="alerts-note">{note}</p>}

        {/* NOTIFICATIONS ON THIS DEVICE */}
        <div className="alerts-box">
          <h3>{t.alPushTitle}</h3>
          {!pushSupported ? (
            <p className="alerts-muted">{t.alPushUnsupported}</p>
          ) : (
            <>
              <p className="alerts-muted">{pushOn ? t.alPushOn : t.alPushOff}</p>
              {avail && !avail.push && <p className="alerts-muted">{t.alPushNoServer}</p>}
              <div className="alerts-actions">
                {pushOn ? (
                  <button type="button" className="text-button" onClick={() => run("push", turnOff)} disabled={busy !== null}>
                    {t.alDisablePush}
                  </button>
                ) : (
                  <button
                    type="button"
                    className="primary-button"
                    onClick={() => run("push", turnOn)}
                    disabled={busy !== null || (avail ? !avail.push : false)}
                  >
                    {t.alEnablePush}
                  </button>
                )}
              </div>
            </>
          )}
          <div className="alerts-actions">
            {(["push", "sms", "email"] as const).map((c) => (
              <button
                key={c}
                type="button"
                className="text-button"
                onClick={() => test(c)}
                disabled={busy !== null || (avail ? !avail[c] : false)}
                title={avail && !avail[c] ? t.alNotConfigured : ""}
              >
                {t.alTest}: {chLabel(c)}
              </button>
            ))}
          </div>
        </div>

        {/* LIMITS AND CHANNELS FOR ONE FIELD */}
        <div className="alerts-box">
          <h3>{t.alThresholds}</h3>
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
          </div>

          {form && (
            <div className="alerts-form">
              <div className="alerts-grid">
                {num("drought_moisture_pct", t.alDroughtMoist)}
                {num("drought_rain_mm", t.alDroughtRain)}
                {num("overwater_moisture_pct", t.alOverMoist)}
                {num("overwater_rain_mm", t.alOverRain)}
                <label>
                  {t.alMlProb}
                  <input
                    type="number"
                    min={50}
                    max={99}
                    value={Math.round(form.ml_probability * 100)}
                    onChange={(e) => setForm({ ...form, ml_probability: Number(e.target.value) / 100 })}
                  />
                </label>
                {num("sensor_stale_hours", t.alStaleHrs, 0.5)}
                {num("critical_reminder_hours", t.alCritRemind, 1)}
                {num("warning_reminder_hours", t.alWarnRemind, 1)}
              </div>

              <h4>{t.alChannels}</h4>
              <div className="alerts-checks">
                <label>
                  <input type="checkbox" checked={form.push_enabled} onChange={(e) => setForm({ ...form, push_enabled: e.target.checked })} />
                  {t.alPushEnable}
                </label>
                <label>
                  <input type="checkbox" checked={form.sms_enabled} onChange={(e) => setForm({ ...form, sms_enabled: e.target.checked })} />
                  {t.alSmsEnable} {avail && !avail.sms && <small>({t.alNotConfigured})</small>}
                </label>
                <label>
                  <input type="checkbox" checked={form.email_enabled} onChange={(e) => setForm({ ...form, email_enabled: e.target.checked })} />
                  {t.alEmailEnable} {avail && !avail.email && <small>({t.alNotConfigured})</small>}
                </label>
              </div>

              <div className="alerts-grid">
                <label>
                  {t.alSmsMin}
                  <select value={form.sms_min_severity} onChange={(e) => setForm({ ...form, sms_min_severity: e.target.value as AlertSeverity })}>
                    <option value="critical">{t.alCritical}</option>
                    <option value="warning">{t.alWarning}</option>
                  </select>
                </label>
                <label>
                  {t.alEmailMin}
                  <select value={form.email_min_severity} onChange={(e) => setForm({ ...form, email_min_severity: e.target.value as AlertSeverity })}>
                    <option value="critical">{t.alCritical}</option>
                    <option value="warning">{t.alWarning}</option>
                  </select>
                </label>
                <label>
                  {t.alPhone}
                  <input type="tel" placeholder={t.alPhoneHint} value={form.sms_phone ?? ""} onChange={(e) => setForm({ ...form, sms_phone: e.target.value })} />
                </label>
                <label>
                  {t.alSupEmail}
                  <input type="email" value={form.supervisor_email ?? ""} onChange={(e) => setForm({ ...form, supervisor_email: e.target.value })} />
                </label>
                <label>
                  {t.alLangLabel}
                  <select value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value as "en" | "hi" | "kn" })}>
                    <option value="en">English</option>
                    <option value="hi">हिन्दी</option>
                    <option value="kn">ಕನ್ನಡ</option>
                  </select>
                </label>
              </div>

              <h4>{t.alTplTitle}</h4>
              <p className="alerts-muted">{t.alTplBlank}</p>
              <div className="tpl-words" aria-label={t.alTplWordsLabel}>
                {tplInfo &&
                  Object.entries(tplInfo.variables).map(([w, meaning]) => (
                    <button key={w} type="button" className="tpl-word" title={meaning} onClick={() => addWord(w)}>
                      {`{${w}}`}
                    </button>
                  ))}
              </div>
              <p className="alerts-muted">{t.alTplWords}</p>
              <div className="alerts-grid tpl-grid">
                <label className="tpl-wide">
                  {t.alTplSms}
                  <textarea
                    rows={5}
                    maxLength={400}
                    placeholder={tplInfo?.defaults.sms_template}
                    value={form.sms_template ?? ""}
                    onFocus={() => setTplField("sms_template")}
                    onChange={(e) => { setForm({ ...form, sms_template: e.target.value }); setPreview(null); }}
                  />
                </label>
                <label className="tpl-wide">
                  {t.alTplSubject}
                  <input
                    type="text"
                    maxLength={150}
                    placeholder={tplInfo?.defaults.email_subject_template}
                    value={form.email_subject_template ?? ""}
                    onFocus={() => setTplField("email_subject_template")}
                    onChange={(e) => { setForm({ ...form, email_subject_template: e.target.value }); setPreview(null); }}
                  />
                </label>
                <label className="tpl-wide">
                  {t.alTplIntro}
                  <textarea
                    rows={2}
                    maxLength={600}
                    value={form.email_intro ?? ""}
                    onFocus={() => setTplField("email_intro")}
                    onChange={(e) => { setForm({ ...form, email_intro: e.target.value }); setPreview(null); }}
                  />
                </label>
                <label className="tpl-wide">
                  {t.alTplSign}
                  <textarea
                    rows={2}
                    maxLength={200}
                    placeholder={tplInfo?.defaults.email_signature}
                    value={form.email_signature ?? ""}
                    onFocus={() => setTplField("email_signature")}
                    onChange={(e) => { setForm({ ...form, email_signature: e.target.value }); setPreview(null); }}
                  />
                </label>
              </div>
              <div className="alerts-actions">
                <button type="button" className="text-button" onClick={showPreview} disabled={busy !== null}>{t.alTplPreview}</button>
                <button type="button" className="text-button" onClick={resetWording} disabled={busy !== null}>{t.alTplReset}</button>
              </div>
              {preview && (
                <div className="tpl-preview">
                  <p className="alerts-muted">{t.alTplSample}</p>
                  <h5>{t.alTplSms}</h5>
                  <pre>{preview.sms}</pre>
                  <h5>{t.alTplSubject}</h5>
                  <pre>{preview.email_subject}</pre>
                  <h5>Email</h5>
                  <pre>{preview.email_text}</pre>
                </div>
              )}
              <button type="button" className="primary-button" onClick={save} disabled={busy !== null}>
                {t.alSave}
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );

  if (fields.length === 0) return null;

  return (
    <>
      <div className="nav-icon-group">
        <div className="bell-wrap">
          <button
            type="button"
            className={`nav-icon-btn${pushOn ? " is-on" : ""}`}
            onClick={() => setBellOpen((v) => !v)}
            aria-expanded={bellOpen}
            aria-label={bellLabel}
            title={pushOn ? t.alBellOn : t.alBellOff}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
              <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
              {!pushOn && <path d="M3 3l18 18" />}
            </svg>
          </button>

          {bellOpen && (
            <div className="bell-pop" role="dialog" aria-label={t.alBellTitle}>
              <div className="bell-pop-head">
                <strong>{t.alBellTitle}</strong>
                <label className="bell-switch" title={pushOn ? t.alBellOn : t.alBellOff}>
                  <span>{t.alDeviceNotif}</span>
                  <input type="checkbox" checked={pushOn} onChange={toggleDevicePush} disabled={busy === "push"} />
                  <i aria-hidden="true" />
                </label>
              </div>

              {latest.length === 0 ? (
                <p className="bell-empty">{t.alNoNew}</p>
              ) : (
                <ul className="bell-list">
                  {latest.map((a) => {
                    const text = a.texts[code] ?? a.texts.en ?? { title: a.title, message: a.message };
                    return (
                      <li key={a.id} className={`bell-item sev-${a.severity}`}>
                        <strong>{text.title}</strong>
                        <p>{text.message}</p>
                        <div className="bell-item-foot">
                          <time>{new Date(a.created_at).toLocaleString()}</time>
                          <button type="button" className="bell-link" onClick={() => gotIt(a.id)}>
                            {t.alAck}
                          </button>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}

              <button
                type="button"
                className="bell-viewall"
                onClick={() => {
                  setBellOpen(false);
                  onViewAll?.();
                }}
              >
                {t.alViewAll} →
              </button>
            </div>
          )}
        </div>

        <button type="button" className="nav-icon-btn" onClick={openSettings} aria-label={t.alSettingsBtn} title={t.alSettingsBtn}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <circle cx="12" cy="12" r="3" />
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.6 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.6a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
          </svg>
        </button>
      </div>
      {modal && createPortal(modal, portalTarget as Element)}
    </>
  );
}
