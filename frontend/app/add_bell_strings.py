"""Adds the 4 bell / settings labels to app/i18n.ts. Run once from the frontend folder:  python add_bell_strings.py"""
import json
import sys

EN = {"alBellOn": "Notifications ON. Tap to turn off.", "alBellOff": "Notifications OFF. Tap to turn on.",
      "alSettingsBtn": "Alert settings", "alClose": "Close"}
HI = {"alBellOn": "नोटिफिकेशन चालू हैं। बंद करने के लिए दबाएँ।", "alBellOff": "नोटिफिकेशन बंद हैं। चालू करने के लिए दबाएँ।",
      "alSettingsBtn": "अलर्ट सेटिंग", "alClose": "बंद करें"}
KN = {"alBellOn": "ನೋಟಿಫಿಕೇಶನ್ ಆನ್ ಇದೆ. ಆಫ್ ಮಾಡಲು ಒತ್ತಿ.", "alBellOff": "ನೋಟಿಫಿಕೇಶನ್ ಆಫ್ ಇದೆ. ಆನ್ ಮಾಡಲು ಒತ್ತಿ.",
      "alSettingsBtn": "ಎಚ್ಚರಿಕೆ ಸೆಟ್ಟಿಂಗ್", "alClose": "ಮುಚ್ಚಿ"}

PATH = sys.argv[1] if len(sys.argv) > 1 else "app/i18n.ts"
s = open(PATH, encoding="utf-8").read()
if "alBellOn" in s:
    print("Already added - nothing to do.")
    sys.exit(0)
parts = s.split("  advNote:")
assert len(parts) == 4, f"expected 3 'advNote:' entries, found {len(parts) - 1}"
out = parts[0]
for d, rest in zip((EN, HI, KN), parts[1:]):
    out += "".join(f"  {k}: {json.dumps(v, ensure_ascii=False)},\n" for k, v in d.items()) + "  advNote:" + rest
open(PATH, "w", encoding="utf-8").write(out)
print(len(EN))
