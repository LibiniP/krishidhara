"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import type { Strings } from "./i18n";

export type TabId = "home" | "fields" | "sensors" | "monitor" | "advice" | "alerts";

type Props = {
  tab: TabId;
  setTab: (tab: TabId) => void;
  t: Strings;
};

const ICONS: Record<TabId, React.ReactNode> = {
  home: (
    <>
      <path d="M3 11.5 12 4l9 7.5" />
      <path d="M5.5 10.5V20h13v-9.5" />
      <path d="M10 20v-5h4v5" />
    </>
  ),
  fields: (
    <>
      <rect x="3" y="4" width="8" height="7" rx="1.5" />
      <rect x="13" y="4" width="8" height="7" rx="1.5" />
      <rect x="3" y="13" width="8" height="7" rx="1.5" />
      <rect x="13" y="13" width="8" height="7" rx="1.5" />
    </>
  ),
  sensors: (
    <>
      <circle cx="12" cy="12" r="2" />
      <path d="M8.5 8.5a5 5 0 0 0 0 7" />
      <path d="M15.5 8.5a5 5 0 0 1 0 7" />
      <path d="M5.5 5.5a9 9 0 0 0 0 13" />
      <path d="M18.5 5.5a9 9 0 0 1 0 13" />
    </>
  ),
  monitor: (
    <>
      <path d="M4 20V4" />
      <path d="M4 20h16" />
      <path d="m7 15 4-5 3 3 5-7" />
    </>
  ),
  advice: <path d="M12 3s6 6.3 6 11a6 6 0 0 1-12 0c0-4.7 6-11 6-11Z" />,
  alerts: (
    <>
      <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
      <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
    </>
  ),
};

export const TAB_CHANGED_EVENT = "krishidhara:tab-changed";

/** Bottom navigation bar of the dashboard (fixed to the bottom of the screen). */
export default function BottomNav({ tab, setTab, t }: Props) {
  const [target, setTarget] = useState<Element | null>(null);

  useEffect(() => {
    // The bar is drawn inside the dashboard root so the dashboard colours apply to it.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setTarget(document.querySelector(".dashboard-page"));
  }, []);

  const items: { id: TabId; label: string }[] = [
    { id: "home", label: t.tabHome },
    { id: "fields", label: t.tabFields },
    { id: "sensors", label: t.tabSensors },
    { id: "monitor", label: t.tabMonitor },
    { id: "advice", label: t.tabAdvice },
    { id: "alerts", label: t.tabAlerts },
  ];

  if (!target) return null;

  return createPortal(
    <nav className="bottom-nav" aria-label="Dashboard sections">
      {items.map((item) => (
        <button
          key={item.id}
          type="button"
          className={`bottom-nav-item${tab === item.id ? " is-active" : ""}`}
          onClick={() => {
            setTab(item.id);
            window.dispatchEvent(new Event(TAB_CHANGED_EVENT)); // lets the alert checker run when a tab is opened
          }}
          aria-current={tab === item.id ? "page" : undefined}
        >
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            {ICONS[item.id]}
          </svg>
          <span>{item.label}</span>
        </button>
      ))}
    </nav>,
    target
  );
}
