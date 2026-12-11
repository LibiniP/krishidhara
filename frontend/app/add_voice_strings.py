"""Adds the labels for the microphone button to i18n.ts (English, Hindi, Kannada).
Run from the frontend folder:   python add_voice_strings.py app/i18n.ts   (prints 5; safe to run twice)"""
import json
import sys

EN = {"voiceTap": "Speak your question", "voiceStop": "Stop and send", "voiceListening": "Listening...",
      "voiceNoMic": "The microphone is not allowed or not available. Please allow it in the browser.",
      "voiceNothing": "I could not hear anything. Please try again."}
HI = {"voiceTap": "बोलकर पूछें", "voiceStop": "रोकें और भेजें", "voiceListening": "सुन रहा हूँ...",
      "voiceNoMic": "माइक्रोफ़ोन की अनुमति नहीं है या उपलब्ध नहीं है। कृपया ब्राउज़र में अनुमति दें।",
      "voiceNothing": "कुछ सुनाई नहीं दिया। कृपया फिर कोशिश करें।"}
KN = {"voiceTap": "ಮಾತನಾಡಿ ಕೇಳಿ", "voiceStop": "ನಿಲ್ಲಿಸಿ ಕಳುಹಿಸಿ", "voiceListening": "ಕೇಳುತ್ತಿದ್ದೇನೆ...",
      "voiceNoMic": "ಮೈಕ್ರೊಫೋನ್ ಅನುಮತಿ ಇಲ್ಲ ಅಥವಾ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಅನುಮತಿಸಿ.",
      "voiceNothing": "ಏನೂ ಕೇಳಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ."}
path = sys.argv[1] if len(sys.argv) > 1 else "app/i18n.ts"
s = open(path, encoding="utf-8").read()
if "voiceTap:" in s:
    print("Already added - nothing to do."); sys.exit(0)
parts = s.split("  advNote:")
assert len(parts) == 4, "expected 3 'advNote:' entries"
out = parts[0]
for d, rest in zip((EN, HI, KN), parts[1:]):
    out += "".join(f"  {k}: {json.dumps(v, ensure_ascii=False)},\n" for k, v in d.items()) + "  advNote:" + rest
open(path, "w", encoding="utf-8").write(out)
print(len(EN))
