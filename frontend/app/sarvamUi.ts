"use client";

// Hindi and Kannada interface text is NOT written by hand any more.
// This hook asks Sarvam AI (through the backend) to translate the English text, keeps the result in the browser,
// and fills translations.Hindi / translations.Kannada. Until a sentence is ready (or if Sarvam cannot do it) the English is shown.

import { useEffect, useState } from "react";
import { translateUiBatch } from "./api";
import { ENGLISH_STRINGS, HANDWRITTEN_KEYS, translations } from "./i18n";
import type { LanguageName, Strings } from "./i18n";

const CODE: Record<string, "hi" | "kn"> = { Hindi: "hi", Kannada: "kn" };
const CHUNK = 60;
const memory: Record<string, Record<string, string>> = {};
// Your hand-written Hindi/Kannada, kept exactly as it is. Sarvam only adds sentences that are not in it.
const BASE: Partial<Record<LanguageName, Strings>> = { Hindi: translations.Hindi, Kannada: translations.Kannada };   // language code -> { key: translated }

function fingerprint(): string {
  let h = 5381;
  const src = Object.entries(ENGLISH_STRINGS).map(([k, v]) => k + "=" + v).join("\n");
  for (let i = 0; i < src.length; i++) h = ((h << 5) + h + src.charCodeAt(i)) | 0;
  return (h >>> 0).toString(36);
}

function apply(language: LanguageName, map: Record<string, string>) {
  translations[language] = { ...(BASE[language] ?? ENGLISH_STRINGS), ...map } as Strings;
}

export type SarvamUiState = { loading: boolean; failed: boolean };

/** Call once near the top of the page, BEFORE reading translations[language]. */
export function useSarvamStrings(language: LanguageName): SarvamUiState {
  const [, setVersion] = useState(0);
  const [state, setState] = useState<SarvamUiState>({ loading: false, failed: false });

  useEffect(() => {
    const code = CODE[language];
    if (!code) {
      setState({ loading: false, failed: false });
      return;
    }
    let cancelled = false;
    const storeKey = `krishidhara_ui2_${code}_${fingerprint()}`;   // new name: old saved translations are ignored
    const handwritten = new Set(HANDWRITTEN_KEYS[language as "Hindi" | "Kannada"] ?? []);

    // 1. what we already have (this visit, or saved in the browser from an earlier one)
    let have = memory[code];
    if (!have) {
      try {
        have = JSON.parse(window.localStorage.getItem(storeKey) || "{}");
      } catch {
        have = {};
      }
      memory[code] = have;
    }
    apply(language, have);
    setVersion((v) => v + 1);

    // 2. ask Sarvam for the rest, a few dozen sentences at a time, showing each batch as it arrives
    const keys = Object.keys(ENGLISH_STRINGS).filter((k) => typeof (ENGLISH_STRINGS as Record<string, unknown>)[k] === "string" && !have[k] && !handwritten.has(k));
    if (keys.length === 0) {
      setState({ loading: false, failed: false });
      return;
    }
    setState({ loading: true, failed: false });
    (async () => {
      let missed = 0;
      for (let i = 0; i < keys.length; i += CHUNK) {
        const part = keys.slice(i, i + CHUNK);
        try {
          const r = await translateUiBatch(code, part.map((k) => (ENGLISH_STRINGS as Record<string, string>)[k]));
          part.forEach((k, j) => {
            const out = r.translations[j];
            if (out) memory[code][k] = out;
            else missed++;
          });
        } catch {
          missed += part.length;
        }
        apply(language, memory[code]);
        if (!cancelled) setVersion((v) => v + 1);
      }
      try {
        window.localStorage.setItem(storeKey, JSON.stringify(memory[code]));
      } catch {
        /* storage may be blocked */
      }
      if (!cancelled) setState({ loading: false, failed: missed > 0 });
    })();
    return () => {
      cancelled = true;
    };
  }, [language]);

  return state;
}
