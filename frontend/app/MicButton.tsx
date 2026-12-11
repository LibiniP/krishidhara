"use client";

import { useRef, useState } from "react";
import { transcribeVoice } from "./api";
import type { LanguageName, Strings } from "./i18n";

const CODE: Record<LanguageName, "en" | "hi" | "kn"> = { English: "en", Hindi: "hi", Kannada: "kn" };
const MAX_SECONDS = 30;

/** Microphone for the chatbot: records the question, Sarvam turns it into text, and onText(text) is called with the words.
 *  Put it next to the chat box and let onText send the text like a typed message. */
export default function MicButton({
  language,
  t,
  onText,
  onError,
  compact = false,
  disabled = false,
}: {
  language: LanguageName;
  t: Strings;
  onText: (text: string) => void;
  /** If given, errors are passed here instead of being shown under the button. */
  onError?: (message: string) => void;
  /** Icon-only button (for next to the chat box). */
  compact?: boolean;
  disabled?: boolean;
}) {
  const [phase, setPhase] = useState<"idle" | "recording" | "working">("idle");
  const [error, setError] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  function fail(message: string) {
    if (onError) onError(message);
    else setError(message);
  }

  async function start() {
    setError("");
    onError?.("");
    if (typeof window === "undefined" || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      fail(t.voiceNoMic);
      return;
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      fail(t.voiceNoMic);
      return;
    }
    chunks.current = [];
    const rec = new MediaRecorder(stream);
    recorder.current = rec;
    rec.ondataavailable = (e) => e.data.size > 0 && chunks.current.push(e.data);
    rec.onstop = () => {
      stream.getTracks().forEach((tr) => tr.stop());
      if (timer.current) clearTimeout(timer.current);
      void send(new Blob(chunks.current, { type: rec.mimeType || "audio/webm" }));
    };
    rec.start();
    setPhase("recording");
    timer.current = setTimeout(stop, MAX_SECONDS * 1000);
  }

  function stop() {
    if (recorder.current && recorder.current.state !== "inactive") recorder.current.stop();
  }

  async function send(blob: Blob) {
    setPhase("working");
    try {
      const heard = await transcribeVoice(blob, CODE[language]);
      if (heard.text) onText(heard.text);
      else fail(t.voiceNothing);
    } catch (e) {
      fail(e instanceof Error ? e.message : t.voiceNothing);
    } finally {
      setPhase("idle");
    }
  }

  return (
    <span className="mic-button-wrap">
      <button
        type="button"
        className={compact ? `chat-mic${phase === "recording" ? " recording" : ""}` : "voice-button"}
        onClick={phase === "recording" ? stop : start}
        disabled={disabled || phase === "working"}
        aria-pressed={phase === "recording"}
        aria-label={phase === "recording" ? t.voiceStop : t.voiceTap}
        title={phase === "recording" ? t.voiceStop : t.voiceTap}
      >
        <span aria-hidden="true">{phase === "recording" ? "■" : phase === "working" ? "…" : "🎤"}</span>
        {!compact && (phase === "recording" ? t.voiceListening : phase === "working" ? "…" : t.voiceTap)}
      </button>
      {error && <small className="error-message">{error}</small>}
    </span>
  );
}
