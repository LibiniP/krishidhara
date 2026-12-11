"use client";

import { useSpeech } from "./useSarvam";
import type { LanguageName, Strings } from "./i18n";

/** "Listen" button for one alert: reads the title, the problem and what to do, in the farmer's language (Sarvam voice). */
export default function AlertSpeaker({ text, language, t }: { text: string; language: LanguageName; t: Strings }) {
  const voice = useSpeech();
  return (
    <span className="alert-speaker">
      <button
        type="button"
        className="voice-button"
        disabled={voice.state === "loading"}
        onClick={() => (voice.state === "playing" ? voice.stop() : voice.speak(text, language))}
      >
        <span aria-hidden="true">{voice.state === "playing" ? "■" : "▶"}</span>
        {voice.state === "loading" ? t.preparing : voice.state === "playing" ? t.stop : t.listen}
      </button>
      {voice.error && <small className="error-message">{voice.error}</small>}
    </span>
  );
}
