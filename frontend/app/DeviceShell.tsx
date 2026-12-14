"use client";

import { useCallback, useEffect, useState } from "react";
import "./deviceshell.css";

// "Phone view" shows the app inside a phone-shaped frame on a big screen. The frame holds the real app at real
// phone width, so the normal mobile layout applies. "Laptop view" is the normal page. Real phones always get
// the full-screen app, and the frame never nests inside itself.
type View = "laptop" | "phone";
const KEY = "krishidhara_view"; // same key and values ("mobile" / "laptop") as the earlier toggle
const PHONE_MAX = 640;
const DISMISS_KEY = "krishidhara_install_dismissed";

type InstallEvent = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> };

const Icon = {
  laptop: (
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="4" y="5" width="16" height="11" rx="1.6" />
      <path d="M2 19h20" />
    </svg>
  ),
  phone: (
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="7" y="2.5" width="10" height="19" rx="2.2" />
      <path d="M11 18.5h2" />
    </svg>
  ),
  install: (
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M12 3v12" />
      <path d="m7 11 5 5 5-5" />
      <path d="M5 20h14" />
    </svg>
  ),
};

function readSaved(): View {
  try {
    const v = localStorage.getItem(KEY);
    return v === "mobile" || v === "phone" ? "phone" : "laptop";
  } catch {
    return "laptop";
  }
}

export default function DeviceShell({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [embedded, setEmbedded] = useState(false);
  const [wide, setWide] = useState(true);
  const [view, setView] = useState<View>("laptop");
  const [frameKey, setFrameKey] = useState(0);
  const [installEvt, setInstallEvt] = useState<InstallEvent | null>(null);
  const [ios, setIos] = useState(false);
  const [installed, setInstalled] = useState(false);
  const [dismissed, setDismissed] = useState(true);
  const [iosHelp, setIosHelp] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    let emb = false;
    try {
      emb = window.self !== window.top || new URLSearchParams(window.location.search).has("embed");
    } catch {
      emb = true;
    }
    setEmbedded(emb);
    setView(readSaved());
    setWide(window.innerWidth > PHONE_MAX);
    const standalone = window.matchMedia("(display-mode: standalone)").matches || (navigator as unknown as { standalone?: boolean }).standalone === true;
    setInstalled(standalone);
    setIos(/iphone|ipad|ipod/i.test(navigator.userAgent) && !standalone);
    try {
      setDismissed(localStorage.getItem(DISMISS_KEY) === "1");
    } catch {
      setDismissed(false);
    }
    setReady(true);
    if (emb) {
      document.documentElement.dataset.embed = "1";
      return;
    }
    const onResize = () => setWide(window.innerWidth > PHONE_MAX);
    const onPrompt = (e: Event) => {
      e.preventDefault();
      setInstallEvt(e as InstallEvent);
    };
    const onInstalled = () => {
      setInstalled(true);
      setInstallEvt(null);
    };
    window.addEventListener("resize", onResize);
    window.addEventListener("beforeinstallprompt", onPrompt);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.removeEventListener("resize", onResize);
      window.removeEventListener("beforeinstallprompt", onPrompt);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMenuOpen(false);
    const onClick = (e: MouseEvent) => {
      if (!(e.target as HTMLElement).closest(".device-menu")) setMenuOpen(false);
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("mousedown", onClick);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("mousedown", onClick);
    };
  }, [menuOpen]);

  const choose = useCallback((next: View) => {
    setMenuOpen(false);
    setView(next);
    try {
      localStorage.setItem(KEY, next === "phone" ? "mobile" : "laptop");
    } catch {
      /* storage blocked: the choice lasts until the page closes */
    }
    setFrameKey((k) => k + 1);
  }, []);

  async function install() {
    if (installEvt) {
      await installEvt.prompt();
      await installEvt.userChoice.catch(() => null);
      setInstallEvt(null);
    } else if (ios) {
      setIosHelp((v) => !v);
    }
  }

  function dismiss() {
    setDismissed(true);
    try {
      localStorage.setItem(DISMISS_KEY, "1");
    } catch {
      /* ignore */
    }
  }

  // Server render and first paint: just the app (same as before this component existed).
  if (!ready || embedded) return <>{children}</>;

  const canInstall = !installed && (installEvt !== null || ios);

  // A real phone: full-screen app, with a small install banner at the top.
  if (!wide) {
    return (
      <>
        {canInstall && !dismissed && (
          <div className="install-banner" role="region" aria-label="Install app">
            <span>Install KrishiDhara on your phone</span>
            <button type="button" onClick={install}>Install</button>
            <button type="button" className="install-close" onClick={dismiss} aria-label="Dismiss">×</button>
            {iosHelp && <p>Tap the Share button, then “Add to Home Screen”.</p>}
          </div>
        )}
        {children}
      </>
    );
  }

  const toolbar = (
    <div className="device-menu">
      <button type="button" className="device-dots" aria-label="View options" aria-haspopup="menu" aria-expanded={menuOpen} onClick={() => setMenuOpen((v) => !v)}>
        <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true">
          <circle cx="12" cy="5" r="2" />
          <circle cx="12" cy="12" r="2" />
          <circle cx="12" cy="19" r="2" />
        </svg>
      </button>
      {menuOpen && (
        <div className="device-toolbar" role="menu" aria-label="View options">
          <div className="device-seg" role="radiogroup" aria-label="Screen view">
            <button type="button" role="radio" aria-checked={view === "laptop"} className={view === "laptop" ? "on" : ""} onClick={() => choose("laptop")}>
              {Icon.laptop}
              <span>Laptop</span>
            </button>
            <button type="button" role="radio" aria-checked={view === "phone"} className={view === "phone" ? "on" : ""} onClick={() => choose("phone")}>
              {Icon.phone}
              <span>Phone</span>
            </button>
          </div>
          {canInstall && (
            <button type="button" className="device-install" onClick={install}>
              {Icon.install}
              <span>Install app</span>
            </button>
          )}
          {iosHelp && <p className="device-help">Tap the Share button, then “Add to Home Screen”.</p>}
        </div>
      )}
    </div>
  );

  if (view === "phone") {
    const src = `${window.location.pathname}?embed=1`;
    return (
      <div className="device-stage">
        <div className="device-caption">KrishiDhara · Phone preview</div>
        <div className="device-phone">
          <div className="device-screen">
            <div className="device-status" aria-hidden="true">
              <i className="device-island" />
            </div>
            <iframe key={frameKey} src={src} title="KrishiDhara in a phone" allow="microphone; clipboard-write" />
            <div className="device-home" aria-hidden="true">
              <i />
            </div>
          </div>
        </div>
        {toolbar}
      </div>
    );
  }

  return (
    <>
      {children}
      {toolbar}
    </>
  );
}
