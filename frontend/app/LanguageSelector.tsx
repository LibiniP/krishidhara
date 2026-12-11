"use client";

import { LANGUAGES } from "./i18n";

type Props = {
  language: string;
  setLanguage: (language: string) => void;
};

// Three-way switch: English, Hindi, Kannada.
export default function LanguageSelector({ language, setLanguage }: Props) {
  return (
    <div className="language-switch" role="radiogroup" aria-label="Choose language">
      {LANGUAGES.map((item) => (
        <button
          key={item.name}
          type="button"
          role="radio"
          aria-checked={language === item.name}
          aria-label={item.label}
          title={item.label}
          className={language === item.name ? "is-active" : ""}
          lang={item.htmlLang}
          onClick={() => setLanguage(item.name)}
        >
          {item.short}
        </button>
      ))}
    </div>
  );
}