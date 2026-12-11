"""Adds the bottom-tab and bell-window labels to i18n.ts.
Run once from the folder that holds i18n.ts:   python add_nav_strings.py i18n.ts"""
import json
import sys

EN = {"tabHome": "Home", "tabFields": "Fields", "tabSensors": "Sensors", "tabMonitor": "Monitor", "tabAdvice": "Advice",
      "tabAlerts": "Alerts", "alBellTitle": "Notifications", "alNoNew": "No new alerts.",
      "alViewAll": "View all alerts", "alDeviceNotif": "On this device"}
HI = {"tabHome": "होम", "tabFields": "खेत", "tabSensors": "सेंसर", "tabMonitor": "निगरानी", "tabAdvice": "सलाह",
      "tabAlerts": "अलर्ट", "alBellTitle": "नोटिफिकेशन", "alNoNew": "कोई नया अलर्ट नहीं।",
      "alViewAll": "सभी अलर्ट देखें", "alDeviceNotif": "इस डिवाइस पर"}
KN = {"tabHome": "ಮುಖಪುಟ", "tabFields": "ಹೊಲಗಳು", "tabSensors": "ಸೆನ್ಸರ್", "tabMonitor": "ಮೇಲ್ವಿಚಾರಣೆ", "tabAdvice": "ಸಲಹೆ",
      "tabAlerts": "ಎಚ್ಚರಿಕೆ", "alBellTitle": "ನೋಟಿಫಿಕೇಶನ್", "alNoNew": "ಹೊಸ ಎಚ್ಚರಿಕೆ ಇಲ್ಲ.",
      "alViewAll": "ಎಲ್ಲಾ ಎಚ್ಚರಿಕೆ ನೋಡಿ", "alDeviceNotif": "ಈ ಸಾಧನದಲ್ಲಿ"}

PATH = sys.argv[1] if len(sys.argv) > 1 else "app/i18n.ts"
s = open(PATH, encoding="utf-8").read()
if "tabHome" in s:
    print("Already added - nothing to do.")
    sys.exit(0)
parts = s.split("  advNote:")
assert len(parts) == 4, f"expected 3 'advNote:' entries, found {len(parts) - 1}"
out = parts[0]
for d, rest in zip((EN, HI, KN), parts[1:]):
    out += "".join(f"  {k}: {json.dumps(v, ensure_ascii=False)},\n" for k, v in d.items()) + "  advNote:" + rest
open(PATH, "w", encoding="utf-8").write(out)
print(len(EN))
