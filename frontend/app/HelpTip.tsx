"use client";

import { useEffect, useId, useRef, useState } from "react";
import type { LanguageName } from "./i18n";
import { TIPS } from "./helpTips";
import type { TipId } from "./helpTips";
import "./helptip.css";

const LABEL: Record<LanguageName, string> = { English: "What does this mean?", Hindi: "इसका मतलब क्या है?", Kannada: "ಇದರ ಅರ್ಥವೇನು?" };

// A small (?) button. Hover, keyboard focus or a tap shows a short explanation. Esc or tapping elsewhere closes it.
export default function HelpTip({ id, language, align = "center" }: { id: TipId; language: LanguageName; align?: "center" | "left" | "right" }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLSpanElement>(null);
  const popId = useId();

  useEffect(() => {
    if (!open) return;
    const away = (e: Event) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false);
    };
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);

  return (
    <span
      ref={box}
      className={`help-tip${align === "left" ? " help-left" : align === "right" ? " help-right" : ""}`}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        className="help-tip-btn"
        aria-label={LABEL[language]}
        aria-expanded={open}
        aria-describedby={open ? popId : undefined}
        onClick={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setOpen((o) => !o);
        }}
      >
        ?
      </button>
      {open && (
        <span role="tooltip" id={popId} className="help-tip-pop" lang={language === "Hindi" ? "hi" : language === "Kannada" ? "kn" : "en"}>
          {TIPS[id][language]}
        </span>
      )}
    </span>
  );
}
