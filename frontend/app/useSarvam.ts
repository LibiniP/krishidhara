"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { speakText, translateTexts } from "./api";
import type { LanguageName } from "./i18n";

const cache = new Map<string, string>();

// Translate one English sentence into the chosen language through the backend (Sarvam AI).
// English returns the text as it is. On failure the English text is kept and `failed` is true.
export function useTranslated(text: string, language: LanguageName) {
  const key = `${language}::${text}`;
  const [fetched, setFetched] = useState<{ key: string; failed: boolean } | null>(null);
  const needsFetch = !!text && language !== "English" && !cache.has(key);

  useEffect(() => {
    if (!needsFetch) return;
    let cancelled = false;

    translateTexts([text], language)
      .then(([result]) => {
        cache.set(key, result);
        if (!cancelled) setFetched({ key, failed: false });
      })
      .catch(() => {
        if (!cancelled) setFetched({ key, failed: true });
      });

    return () => {
      cancelled = true;
    };
  }, [needsFetch, key, text, language]);

  if (!text || language === "English") {
    return { translated: text, loading: false, failed: false };
  }
  const hit = cache.get(key);
  if (hit !== undefined) {
    return { translated: hit, loading: false, failed: false };
  }
  if (fetched?.key === key && fetched.failed) {
    return { translated: text, loading: false, failed: true };
  }
  return { translated: text, loading: true, failed: false };
}

// Translate a short list of English phrases (for example the weather conditions in the forecast)
// in ONE request. Returns a lookup: english phrase -> translated phrase. Missing entries stay English.
export function useTranslatedMap(texts: string[], language: LanguageName) {
  const [version, setVersion] = useState(0);
  const key = texts.join("\n");
  const list = useMemo(() => (key ? key.split("\n") : []), [key]);

  useEffect(() => {
    if (language === "English") return;
    const missing = list.filter((text) => !cache.has(`${language}::${text}`));
    if (missing.length === 0) return;

    let cancelled = false;
    translateTexts(missing, language)
      .then((results) => {
        missing.forEach((text, i) => cache.set(`${language}::${text}`, results[i]));
      })
      .catch(() => {
        // keep English for anything that could not be translated
      })
      .finally(() => {
        if (!cancelled) setVersion((v) => v + 1);
      });

    return () => {
      cancelled = true;
    };
  }, [list, language]);

  // `version` changes when new translations arrive, so the lookup is rebuilt.
  return useMemo(() => {
    const map: Record<string, string> = {};
    for (const text of list) {
      map[text] = language === "English" ? text : (cache.get(`${language}::${text}`) ?? text);
    }
    return map;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [list, language, version]);
}

// Read text aloud with Sarvam's text-to-speech.
export function useSpeech() {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [state, setState] = useState<"idle" | "loading" | "playing">("idle");
  const [error, setError] = useState("");

  function stop() {
    audioRef.current?.pause();
    audioRef.current = null;
    setState("idle");
  }

  async function speak(text: string, language: LanguageName) {
    stop();
    setError("");
    setState("loading");
    try {
      const { mime_type, audio_base64 } = await speakText(text, language);
      const audio = new Audio(`data:${mime_type};base64,${audio_base64}`);
      audioRef.current = audio;
      audio.onended = () => setState("idle");
      audio.onerror = () => {
        setError("Could not play the audio.");
        setState("idle");
      };
      await audio.play();
      setState("playing");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Voice is unavailable.");
      setState("idle");
    }
  }

  useEffect(() => () => audioRef.current?.pause(), []);

  return { state, error, speak, stop };
}