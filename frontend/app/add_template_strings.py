"""Adds the labels for the SMS / email wording editor to i18n.ts (English, Hindi, Kannada).
Run once from the folder that holds i18n.ts:   python add_template_strings.py i18n.ts"""
import json
import sys

EN = {
 "alTplTitle": "Message wording (SMS and email)",
 "alTplBlank": "Leave a box empty to use the standard wording. Tap a word below to add it; it is replaced by the real value when the message is sent.",
 "alTplWordsLabel": "Words you can use",
 "alTplWords": "{message} and {action} are translated into the chosen language automatically. Your own text around them stays as you typed it.",
 "alTplSms": "SMS text",
 "alTplSubject": "Email subject",
 "alTplIntro": "Email opening note (optional)",
 "alTplSign": "Email signature",
 "alTplPreview": "Show example",
 "alTplReset": "Use standard wording",
 "alTplSample": "Example only: the numbers are samples, nothing is sent."
}
HI = {
 "alTplTitle": "संदेश के शब्द (एसएमएस और ईमेल)",
 "alTplBlank": "मानक शब्दों के लिए बॉक्स खाली छोड़ें। नीचे दिए शब्द पर दबाकर जोड़ें; संदेश भेजते समय वह असली मान से बदल जाता है।",
 "alTplWordsLabel": "उपयोग करने योग्य शब्द",
 "alTplWords": "{message} और {action} चुनी हुई भाषा में अपने आप अनुवादित होते हैं। इनके आसपास आपका लिखा पाठ वैसा ही रहता है।",
 "alTplSms": "एसएमएस पाठ",
 "alTplSubject": "ईमेल का विषय",
 "alTplIntro": "ईमेल की शुरुआती टिप्पणी (वैकल्पिक)",
 "alTplSign": "ईमेल हस्ताक्षर",
 "alTplPreview": "उदाहरण दिखाएं",
 "alTplReset": "मानक शब्द उपयोग करें",
 "alTplSample": "केवल उदाहरण: संख्याएं नमूना हैं, कुछ भेजा नहीं जाता।"
}
KN = {
 "alTplTitle": "ಸಂದೇಶದ ಪದಗಳು (ಎಸ್ಎಂಎಸ್ ಮತ್ತು ಇಮೇಲ್)",
 "alTplBlank": "ಸಾಮಾನ್ಯ ಪದಗಳಿಗಾಗಿ ಬಾಕ್ಸ್ ಖಾಲಿ ಬಿಡಿ. ಕೆಳಗಿನ ಪದವನ್ನು ಒತ್ತಿ ಸೇರಿಸಿ; ಸಂದೇಶ ಕಳುಹಿಸುವಾಗ ಅದು ನಿಜವಾದ ಮೌಲ್ಯದಿಂದ ಬದಲಾಗುತ್ತದೆ.",
 "alTplWordsLabel": "ಬಳಸಬಹುದಾದ ಪದಗಳು",
 "alTplWords": "{message} ಮತ್ತು {action} ಆಯ್ಕೆ ಮಾಡಿದ ಭಾಷೆಗೆ ತಾನಾಗಿ ಅನುವಾದವಾಗುತ್ತವೆ. ಅವುಗಳ ಸುತ್ತ ನೀವು ಬರೆದ ಪಠ್ಯ ಹಾಗೆಯೇ ಇರುತ್ತದೆ.",
 "alTplSms": "ಎಸ್ಎಂಎಸ್ ಪಠ್ಯ",
 "alTplSubject": "ಇಮೇಲ್ ವಿಷಯ",
 "alTplIntro": "ಇಮೇಲ್ ಆರಂಭದ ಟಿಪ್ಪಣಿ (ಐಚ್ಛಿಕ)",
 "alTplSign": "ಇಮೇಲ್ ಸಹಿ",
 "alTplPreview": "ಉದಾಹರಣೆ ತೋರಿಸಿ",
 "alTplReset": "ಸಾಮಾನ್ಯ ಪದಗಳನ್ನು ಬಳಸಿ",
 "alTplSample": "ಉದಾಹರಣೆ ಮಾತ್ರ: ಸಂಖ್ಯೆಗಳು ಮಾದರಿ, ಏನನ್ನೂ ಕಳುಹಿಸಿಲ್ಲ."
}

PATH = sys.argv[1] if len(sys.argv) > 1 else "app/i18n.ts"
s = open(PATH, encoding="utf-8").read()
if "alTplTitle:" in s:
    print("Already added - nothing to do.")
    sys.exit(0)
parts = s.split("  advNote:")
assert len(parts) == 4, f"expected 3 'advNote:' entries, found {len(parts) - 1}"
out = parts[0]
for d, rest in zip((EN, HI, KN), parts[1:]):
    out += "".join(f"  {k}: {json.dumps(v, ensure_ascii=False)},\n" for k, v in d.items()) + "  advNote:" + rest
open(PATH, "w", encoding="utf-8").write(out)
print(len(EN))
