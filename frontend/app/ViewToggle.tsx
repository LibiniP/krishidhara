"use client";

import { useEffect, useState } from "react";

type View = "mobile" | "laptop";
const KEY = "krishidhara_view";

function apply(view: View) {
  document.documentElement.dataset.view = view;
}

export default function ViewToggle() {
  const [view, setView] = useState<View>("laptop");

  useEffect(() => {
    let saved: string | null = null;
    try {
      saved = localStorage.getItem(KEY);
    } catch {}
    const initial: View =
      saved === "mobile" || saved === "laptop"
        ? saved
        : window.innerWidth <= 640
          ? "mobile"
          : "laptop";
    setView(initial);
    apply(initial);
  }, []);

  function toggle() {
    const next: View = view === "mobile" ? "laptop" : "mobile";
    setView(next);
    apply(next);
    try {
      localStorage.setItem(KEY, next);
    } catch {}
  }

  return (
    <button
      type="button"
      className="view-toggle"
      onClick={toggle}
      aria-label={view === "mobile" ? "Switch to laptop view" : "Switch to phone view"}
      title={view === "mobile" ? "Phone view (tap for laptop view)" : "Laptop view (tap for phone view)"}
    >
      {view === "mobile" ? "📱" : "💻"}
    </button>
  );
}
