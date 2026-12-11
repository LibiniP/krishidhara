"use client";

import { useEffect, useRef, useState } from "react";
import { askKrishiDhara } from "./api";
import type { ChatTurn } from "./api";
import { translations } from "./i18n";
import type { LanguageName, Strings } from "./i18n";
import MicButton from "./MicButton";
import { useSpeech, useTranslatedMap } from "./useSarvam";

// Chat labels are translated by Sarvam AI from the English text.
// The hand-written Hindi/Kannada in i18n.ts is only a fallback if Sarvam is unavailable.
const CHAT_KEYS = [
  "chatOpen", "chatTitle", "chatSub", "chatHello", "chatPlaceholder", "chatSend",
  "chatMinimise", "chatClose", "chatThinking", "chatError", "chatSug1", "chatSug2",
  "chatSug3", "chatSug4", "chatNote", "chatYes", "chatNo",
] as const;

type Props = { language: LanguageName; t: Strings };
type Message = ChatTurn & { id: number; english?: string; failed?: boolean; adviceId?: number };

export default function ChatBot({ language, t: baseT }: Props) {
  const english = translations.English as Strings;
  const words = useTranslatedMap(CHAT_KEYS.map((k) => english[k]), language);
  const t: Strings = { ...baseT };
  if (language !== "English") {
    CHAT_KEYS.forEach((k) => {
      const got = words[english[k]];
      if (got && got !== english[k]) t[k] = got;
    });
  }

  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [pendingAdviceId, setPendingAdviceId] = useState<number | null>(null);
  const [speakingId, setSpeakingId] = useState<number | null>(null);
  const nextId = useRef(1);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const voice = useSpeech();
  const [voiceError, setVoiceError] = useState("");

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages, busy, open]);

  useEffect(() => {
    if (open) inputRef.current?.focus();
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  async function send(raw: string, answer: "yes" | "no" | null = null) {
    const question = raw.trim();
    if (!question || busy) return;
    const history: ChatTurn[] = messages.map(({ role, text: m, english: en }) => ({
      role,
      text: role === "bot" ? (en ?? m) : m,
    }));
    setMessages((m) => [...m, { id: nextId.current++, role: "user", text: question }]);
    setText("");
    setBusy(true);
    try {
      const res = await askKrishiDhara(question, language, history, pendingAdviceId, answer);
      setMessages((m) => [
        ...m,
        {
          id: nextId.current++,
          role: "bot",
          text: res.reply,
          english: res.reply_english,
          failed: !res.translated,
          adviceId: res.ask_feedback && res.advice_id ? res.advice_id : undefined,
        },
      ]);
      // Ask only once: remember the advice while we wait for yes / no, otherwise forget it.
      setPendingAdviceId(res.ask_feedback && res.advice_id ? res.advice_id : null);
      // Tell the advice history card to reload (a new recommendation or a saved answer).
      if (res.advice_id) window.dispatchEvent(new Event("krishidhara:advice-changed"));
    } catch {
      setMessages((m) => [...m, { id: nextId.current++, role: "bot", text: t.chatError, failed: true }]);
    } finally {
      setBusy(false);
    }
  }

  // The microphone calls the newest send(), so it always sees the latest messages.
  const sendRef = useRef(send);
  useEffect(() => {
    sendRef.current = send;
  });

  function listen(msg: Message) {
    if (speakingId === msg.id && voice.state === "playing") {
      voice.stop();
      return;
    }
    setSpeakingId(msg.id);
    // If translation failed the reply is English, so use the English voice.
    voice.speak(msg.text, msg.failed ? "English" : language);
  }

  const suggestions = [t.chatSug1, t.chatSug2, t.chatSug3, t.chatSug4];

  return (
    <div className="chatbot">
      {open && (
        <section className="chat-window" role="dialog" aria-label={t.chatTitle}>
          <header className="chat-head">
            <div>
              <strong>{t.chatTitle}</strong>
              <small>{t.chatSub}</small>
            </div>
            <div className="chat-head-actions">
              <button type="button" onClick={() => setOpen(false)} aria-label={t.chatMinimise} title={t.chatMinimise}>
                <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M5 12h14" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" /></svg>
              </button>
              <button
                type="button"
                onClick={() => {
                  voice.stop();
                  setMessages([]);
                  setOpen(false);
                }}
                aria-label={t.chatClose}
                title={t.chatClose}
              >
                <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" /></svg>
              </button>
            </div>
          </header>

          <div className="chat-body" aria-live="polite">
            <div className="chat-msg bot">
              <p>{t.chatHello}</p>
            </div>

            {messages.length === 0 && (
              <div className="chat-suggestions">
                {suggestions.map((s) => (
                  <button key={s} type="button" onClick={() => send(s)}>
                    {s}
                  </button>
                ))}
              </div>
            )}

            {messages.map((m) => (
              <div key={m.id} className={`chat-msg ${m.role}`}>
                <p>{m.text}</p>
                {m.adviceId !== undefined && m.adviceId === pendingAdviceId && !busy && (
                  <div className="chat-yesno">
                    <button type="button" onClick={() => send(t.chatYes, "yes")}>{t.chatYes}</button>
                    <button type="button" onClick={() => send(t.chatNo, "no")}>{t.chatNo}</button>
                  </div>
                )}
                {m.role === "bot" && (
                  <button type="button" className="chat-listen" onClick={() => listen(m)} disabled={voice.state === "loading" && speakingId === m.id}>
                    <span aria-hidden="true">{speakingId === m.id && voice.state === "playing" ? "■" : "▶"}</span>
                    {speakingId === m.id && voice.state === "playing" ? t.stop : t.listen}
                  </button>
                )}
              </div>
            ))}

            {busy && (
              <div className="chat-msg bot">
                <p className="chat-thinking">{t.chatThinking}</p>
              </div>
            )}
            <div ref={endRef} />
          </div>

          <form
            className="chat-input"
            onSubmit={(e) => {
              e.preventDefault();
              send(text);
            }}
          >
            <input
              ref={inputRef}
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder={t.chatPlaceholder}
              maxLength={500}
              aria-label={t.chatPlaceholder}
            />
            <MicButton
              compact
              language={language}
              t={t}
              disabled={busy}
              onText={(spoken) => void sendRef.current(spoken)}
              onError={setVoiceError}
            />
            <button type="submit" disabled={busy || !text.trim()}>
              {t.chatSend}
            </button>
          </form>
          {voiceError && <p className="chat-note error-message" role="alert">{voiceError}</p>}
          <p className="chat-note">{t.chatNote}</p>
        </section>
      )}

      {!open && (
        <button type="button" className="chat-fab" onClick={() => setOpen(true)} aria-label={t.chatOpen} title={t.chatOpen}>
          <svg viewBox="0 0 32 32" width="28" height="28" aria-hidden="true">
            <path d="M16 4c7.2 0 12 4.4 12 10s-4.8 10-12 10c-1.3 0-2.5-.15-3.6-.4L7 27l1.2-5C5.6 20.1 4 17.3 4 14 4 8.4 8.8 4 16 4z" fill="currentColor" />
            <path d="M16 8.6c2.3 3 3.7 4.7 3.7 6.4a3.7 3.7 0 0 1-7.4 0c0-1.7 1.4-3.4 3.7-6.4z" fill="#f4c542" />
          </svg>
        </button>
      )}
    </div>
  );
}