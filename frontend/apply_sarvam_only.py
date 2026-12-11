"""Removes ALL hand-written Hindi and Kannada from i18n.ts (Sarvam AI translates the English at run time instead)
and adds the English labels for voice.  Safe to run twice.

Run from the frontend folder:   python apply_sarvam_only.py app/i18n.ts
(Make a copy of i18n.ts first if you want to keep the old Hindi/Kannada text.)
"""
import json
import re
import sys

NEW_EN = {
    "voiceAsk": "Ask by voice",
    "voiceTap": "Tap and speak your question",
    "voiceStop": "Stop and send",
    "voiceListening": "Listening...",
    "voiceThinking": "Understanding your question...",
    "voiceYouSaid": "You said",
    "voiceNoMic": "The microphone is not allowed or not available. Please allow it in the browser.",
    "voiceNothing": "I could not hear anything. Please try again.",
    "voiceFailed": "Could not understand the recording. Please try again.",
}

path = sys.argv[1] if len(sys.argv) > 1 else "app/i18n.ts"
s = open(path, encoding="utf-8").read()

# 1. English labels (only into the English block, which comes first)
first_adv = s.index("  advNote:")
todo = {k: v for k, v in NEW_EN.items() if not re.search(rf"^  {k}:", s, flags=re.M)}   # only labels that are not there yet
s = s[:first_adv] + "".join(f"  {k}: {json.dumps(v, ensure_ascii=False)},\n" for k, v in todo.items()) + s[first_adv:]

# 2. delete the hand-written Hindi and Kannada objects
s, n1 = re.subn(r"^const hi: Strings = \{.*?^\};\n\n?", "", s, flags=re.S | re.M)
s, n2 = re.subn(r"^const kn: Strings = \{.*?^\};\n\n?", "", s, flags=re.S | re.M)

# 3. new translations object: Hindi/Kannada start as English and are filled in by sarvamUi.ts
if "ENGLISH_STRINGS" not in s:
  s = re.sub(r"export const translations: Record<LanguageName, Strings> = \{.*?\};",
             "export const ENGLISH_STRINGS: Strings = en;\n\n"
             "// Hindi and Kannada are not written here. sarvamUi.ts fills them with Sarvam AI's translation of the English.\n"
             "export const translations: Record<LanguageName, Strings> = {\n  English: en,\n  Hindi: { ...en },\n  Kannada: { ...en },\n};",
             s, flags=re.S)
s = s.replace("// Fixed interface text in the three supported languages.", "// Fixed interface text. Only English is written here; Hindi and Kannada come from Sarvam AI (sarvamUi.ts).")
open(path, "w", encoding="utf-8").write(s)
print(f"removed Hindi block: {n1}, Kannada block: {n2}")
