"""Adds the labels for the clearer Alerts tab to i18n.ts (English, Hindi, Kannada).
Run once from the folder that holds i18n.ts:   python add_alert_clarity_strings.py i18n.ts"""
import json
import sys

EN = {
 "alStNew": "New", "alStNotified": "Told you", "alStSeen": "Seen", "alStResolved": "Problem gone",
 "alWhat": "What to do", "alWhy": "Why we say this", "alHow": "How we told you",
 "alActiveList": "Problems right now", "alResolvedList": "Earlier problems (now gone)",
 "alNoActive": "No problems right now. Everything looks fine.",
 "alGotIt": "I have seen this", "alSeenNote": "Seen. This does not mean the problem is fixed; we keep watching it.",
 "alGoneAt": "Problem gone since {time}", "alCheckedAt": "Last checked: {time}", "alRemindersSent": "Reminders sent: {n}",
 "alNoAuto": "Alerts are checked when you press “Check now” or when a new soil reading is saved. If a sensor stops sending, press “Check now” to find out.",
 "alCheckDone": "Checked. New problems: {n}. Problems gone: {r}.",
 "alChPush": "App notification", "alChSms": "SMS", "alChEmail": "Email",
 "alOkPush": "Notification sent to your phone or browser.",
 "alOkSms": "Message handed to the SMS service (Twilio). It can take a minute to reach the phone.",
 "alOkEmail": "Email handed to the email service (SendGrid) for the supervisor.",
 "alDlOff": "Not sent: this is turned off for this field.",
 "alDlBelowMin": "Not sent: this problem is less serious than the minimum level you chose.",
 "alDlNoDevice": "Not sent: no phone or browser has turned on app notifications. Tap the bell icon to turn them on.",
 "alDlNoKeys": "Not sent: this service is not set up on the server yet.",
 "alDlNoPhone": "Not sent: no phone number is saved. Add it in settings.",
 "alDlBadPhone": "Failed: the phone number is not valid. Please correct it in settings.",
 "alDlNoEmail": "Not sent: no supervisor email is saved. Add it in settings.",
 "alDlError": "Failed: the service gave an error. We try again on the next check.",
 "alDlUnknown": "No information.",
 "alEvLast": "Last reading received: {time} (value {v})", "alEvNever": "This sensor has never sent a reading.",
 "alEvSilent": "No reading for: {dur} (your limit: {lim} hours)", "alEvSensors": "Sensor on this field: {ids}",
 "alEvFlat": "The sensor sent the same value ({v}) many times in a row.",
 "alEvJump": "The reading jumped from {prev}% to {v}% in one step.", "alEvRange": "The reading {v} is outside the possible 0 to 100%.",
 "alEvMoist": "Soil moisture now: {v}% (your limit: {lim}%)", "alEvMoistNow": "Soil moisture used by the model: {v}%",
 "alEvRainNext": "Rain expected in the next 24 hours: {v} mm", "alEvRainLimit": "This alert is given only when rain is below {lim} mm.",
 "alEvRainPast": "Rain in the last 24 hours: {v} mm",
 "alEvMl": "The AI model is {p}% sure water is needed (your limit: {lim}%)", "alEvMlAmount": "Water suggested: about {mm} mm",
 "alEvTemp": "Air temperature: {v} °C", "alDays": "days", "alHours": "hours",
 "alCritRemind": "Remind again if a critical problem is not fixed (hours)",
 "alWarnRemind": "Remind again if a warning is not fixed (hours)",
}
HI = {
 "alStNew": "नया", "alStNotified": "बताया गया", "alStSeen": "देख लिया", "alStResolved": "समस्या खत्म",
 "alWhat": "क्या करें", "alWhy": "हम ऐसा क्यों कह रहे हैं", "alHow": "हमने कैसे बताया",
 "alActiveList": "अभी की समस्याएं", "alResolvedList": "पुरानी समस्याएं (अब खत्म)",
 "alNoActive": "अभी कोई समस्या नहीं है। सब ठीक लग रहा है।",
 "alGotIt": "मैंने देख लिया", "alSeenNote": "देख लिया। इसका मतलब यह नहीं कि समस्या ठीक हो गई; हम इस पर नज़र रखते हैं।",
 "alGoneAt": "समस्या {time} से खत्म है", "alCheckedAt": "आखिरी जांच: {time}", "alRemindersSent": "भेजे गए रिमाइंडर: {n}",
 "alNoAuto": "अलर्ट तब जांचे जाते हैं जब आप “अभी जांचें” दबाते हैं या नई मिट्टी रीडिंग सेव होती है। अगर सेंसर भेजना बंद कर दे, तो पता करने के लिए “अभी जांचें” दबाएं।",
 "alCheckDone": "जांच हो गई। नई समस्याएं: {n}। खत्म हुई समस्याएं: {r}।",
 "alChPush": "ऐप नोटिफिकेशन", "alChSms": "एसएमएस", "alChEmail": "ईमेल",
 "alOkPush": "आपके फोन या ब्राउज़र पर नोटिफिकेशन भेजा गया।",
 "alOkSms": "संदेश एसएमएस सेवा (Twilio) को सौंपा गया। फोन तक पहुंचने में एक मिनट लग सकता है।",
 "alOkEmail": "सुपरवाइज़र के लिए ईमेल, ईमेल सेवा (SendGrid) को सौंपा गया।",
 "alDlOff": "नहीं भेजा: इस खेत के लिए यह बंद है।",
 "alDlBelowMin": "नहीं भेजा: यह समस्या आपके चुने न्यूनतम स्तर से कम गंभीर है।",
 "alDlNoDevice": "नहीं भेजा: किसी फोन या ब्राउज़र ने ऐप नोटिफिकेशन चालू नहीं किए। चालू करने के लिए घंटी आइकन दबाएं।",
 "alDlNoKeys": "नहीं भेजा: यह सेवा सर्वर पर अभी सेट नहीं है।",
 "alDlNoPhone": "नहीं भेजा: कोई फोन नंबर सेव नहीं है। सेटिंग में जोड़ें।",
 "alDlBadPhone": "विफल: फोन नंबर सही नहीं है। कृपया सेटिंग में ठीक करें।",
 "alDlNoEmail": "नहीं भेजा: सुपरवाइज़र का ईमेल सेव नहीं है। सेटिंग में जोड़ें।",
 "alDlError": "विफल: सेवा से त्रुटि मिली। अगली जांच पर फिर कोशिश करेंगे।",
 "alDlUnknown": "कोई जानकारी नहीं।",
 "alEvLast": "आखिरी रीडिंग: {time} (मान {v})", "alEvNever": "इस सेंसर ने अभी तक कोई रीडिंग नहीं भेजी।",
 "alEvSilent": "रीडिंग नहीं आई: {dur} (आपकी सीमा: {lim} घंटे)", "alEvSensors": "इस खेत का सेंसर: {ids}",
 "alEvFlat": "सेंसर लगातार कई बार एक ही मान ({v}) भेज रहा है।",
 "alEvJump": "रीडिंग एक ही बार में {prev}% से {v}% हो गई।", "alEvRange": "रीडिंग {v} संभव 0 से 100% की सीमा से बाहर है।",
 "alEvMoist": "अभी मिट्टी की नमी: {v}% (आपकी सीमा: {lim}%)", "alEvMoistNow": "मॉडल द्वारा उपयोग की गई मिट्टी की नमी: {v}%",
 "alEvRainNext": "अगले 24 घंटों में अपेक्षित बारिश: {v} मिमी", "alEvRainLimit": "यह अलर्ट तभी आता है जब बारिश {lim} मिमी से कम हो।",
 "alEvRainPast": "पिछले 24 घंटों में बारिश: {v} मिमी",
 "alEvMl": "AI मॉडल {p}% निश्चित है कि पानी चाहिए (आपकी सीमा: {lim}%)", "alEvMlAmount": "सुझाया गया पानी: लगभग {mm} मिमी",
 "alEvTemp": "हवा का तापमान: {v} °C", "alDays": "दिन", "alHours": "घंटे",
 "alCritRemind": "गंभीर समस्या ठीक न हो तो फिर याद दिलाएं (घंटे)",
 "alWarnRemind": "चेतावनी ठीक न हो तो फिर याद दिलाएं (घंटे)",
}
KN = {
 "alStNew": "ಹೊಸದು", "alStNotified": "ತಿಳಿಸಲಾಗಿದೆ", "alStSeen": "ನೋಡಿದ್ದೀರಿ", "alStResolved": "ಸಮಸ್ಯೆ ಮುಗಿದಿದೆ",
 "alWhat": "ಏನು ಮಾಡಬೇಕು", "alWhy": "ನಾವು ಹೀಗೇಕೆ ಹೇಳುತ್ತಿದ್ದೇವೆ", "alHow": "ನಾವು ಹೇಗೆ ತಿಳಿಸಿದೆವು",
 "alActiveList": "ಈಗಿನ ಸಮಸ್ಯೆಗಳು", "alResolvedList": "ಹಿಂದಿನ ಸಮಸ್ಯೆಗಳು (ಈಗ ಮುಗಿದಿವೆ)",
 "alNoActive": "ಈಗ ಯಾವುದೇ ಸಮಸ್ಯೆ ಇಲ್ಲ. ಎಲ್ಲವೂ ಸರಿಯಾಗಿದೆ.",
 "alGotIt": "ನಾನು ನೋಡಿದ್ದೇನೆ", "alSeenNote": "ನೋಡಿದ್ದೀರಿ. ಸಮಸ್ಯೆ ಸರಿಯಾಗಿದೆ ಎಂದಲ್ಲ; ನಾವು ಇದನ್ನು ಗಮನಿಸುತ್ತಲೇ ಇರುತ್ತೇವೆ.",
 "alGoneAt": "{time} ರಿಂದ ಸಮಸ್ಯೆ ಇಲ್ಲ", "alCheckedAt": "ಕೊನೆಯ ಪರಿಶೀಲನೆ: {time}", "alRemindersSent": "ಕಳುಹಿಸಿದ ನೆನಪೋಲೆಗಳು: {n}",
 "alNoAuto": "ನೀವು “ಈಗ ಪರಿಶೀಲಿಸಿ” ಒತ್ತಿದಾಗ ಅಥವಾ ಹೊಸ ಮಣ್ಣಿನ ಓದು ಉಳಿಸಿದಾಗ ಎಚ್ಚರಿಕೆಗಳನ್ನು ಪರಿಶೀಲಿಸಲಾಗುತ್ತದೆ. ಸೆನ್ಸರ್ ಕಳುಹಿಸುವುದು ನಿಲ್ಲಿಸಿದರೆ, ತಿಳಿಯಲು “ಈಗ ಪರಿಶೀಲಿಸಿ” ಒತ್ತಿ.",
 "alCheckDone": "ಪರಿಶೀಲನೆ ಆಯಿತು. ಹೊಸ ಸಮಸ್ಯೆಗಳು: {n}. ಮುಗಿದ ಸಮಸ್ಯೆಗಳು: {r}.",
 "alChPush": "ಆ್ಯಪ್ ನೋಟಿಫಿಕೇಶನ್", "alChSms": "ಎಸ್ಎಂಎಸ್", "alChEmail": "ಇಮೇಲ್",
 "alOkPush": "ನಿಮ್ಮ ಫೋನ್ ಅಥವಾ ಬ್ರೌಸರ್‌ಗೆ ನೋಟಿಫಿಕೇಶನ್ ಕಳುಹಿಸಲಾಗಿದೆ.",
 "alOkSms": "ಸಂದೇಶವನ್ನು ಎಸ್ಎಂಎಸ್ ಸೇವೆಗೆ (Twilio) ನೀಡಲಾಗಿದೆ. ಫೋನ್ ತಲುಪಲು ಒಂದು ನಿಮಿಷ ಬೇಕಾಗಬಹುದು.",
 "alOkEmail": "ಮೇಲ್ವಿಚಾರಕರಿಗಾಗಿ ಇಮೇಲ್ ಅನ್ನು ಇಮೇಲ್ ಸೇವೆಗೆ (SendGrid) ನೀಡಲಾಗಿದೆ.",
 "alDlOff": "ಕಳುಹಿಸಿಲ್ಲ: ಈ ಹೊಲಕ್ಕೆ ಇದು ಆಫ್ ಆಗಿದೆ.",
 "alDlBelowMin": "ಕಳುಹಿಸಿಲ್ಲ: ಈ ಸಮಸ್ಯೆ ನೀವು ಆರಿಸಿದ ಕನಿಷ್ಠ ಮಟ್ಟಕ್ಕಿಂತ ಕಡಿಮೆ ಗಂಭೀರವಾಗಿದೆ.",
 "alDlNoDevice": "ಕಳುಹಿಸಿಲ್ಲ: ಯಾವುದೇ ಫೋನ್ ಅಥವಾ ಬ್ರೌಸರ್ ಆ್ಯಪ್ ನೋಟಿಫಿಕೇಶನ್ ಆನ್ ಮಾಡಿಲ್ಲ. ಆನ್ ಮಾಡಲು ಗಂಟೆ ಐಕಾನ್ ಒತ್ತಿ.",
 "alDlNoKeys": "ಕಳುಹಿಸಿಲ್ಲ: ಈ ಸೇವೆಯನ್ನು ಸರ್ವರ್‌ನಲ್ಲಿ ಇನ್ನೂ ಸಿದ್ಧಪಡಿಸಿಲ್ಲ.",
 "alDlNoPhone": "ಕಳುಹಿಸಿಲ್ಲ: ಫೋನ್ ಸಂಖ್ಯೆ ಉಳಿಸಿಲ್ಲ. ಸೆಟ್ಟಿಂಗ್‌ನಲ್ಲಿ ಸೇರಿಸಿ.",
 "alDlBadPhone": "ವಿಫಲ: ಫೋನ್ ಸಂಖ್ಯೆ ಸರಿಯಿಲ್ಲ. ದಯವಿಟ್ಟು ಸೆಟ್ಟಿಂಗ್‌ನಲ್ಲಿ ಸರಿಪಡಿಸಿ.",
 "alDlNoEmail": "ಕಳುಹಿಸಿಲ್ಲ: ಮೇಲ್ವಿಚಾರಕರ ಇಮೇಲ್ ಉಳಿಸಿಲ್ಲ. ಸೆಟ್ಟಿಂಗ್‌ನಲ್ಲಿ ಸೇರಿಸಿ.",
 "alDlError": "ವಿಫಲ: ಸೇವೆಯಿಂದ ದೋಷ ಬಂದಿದೆ. ಮುಂದಿನ ಪರಿಶೀಲನೆಯಲ್ಲಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸುತ್ತೇವೆ.",
 "alDlUnknown": "ಮಾಹಿತಿ ಇಲ್ಲ.",
 "alEvLast": "ಕೊನೆಯ ಓದು: {time} (ಮೌಲ್ಯ {v})", "alEvNever": "ಈ ಸೆನ್ಸರ್ ಇನ್ನೂ ಯಾವುದೇ ಓದು ಕಳುಹಿಸಿಲ್ಲ.",
 "alEvSilent": "ಓದು ಬಂದಿಲ್ಲ: {dur} (ನಿಮ್ಮ ಮಿತಿ: {lim} ಗಂಟೆ)", "alEvSensors": "ಈ ಹೊಲದ ಸೆನ್ಸರ್: {ids}",
 "alEvFlat": "ಸೆನ್ಸರ್ ಸತತವಾಗಿ ಅದೇ ಮೌಲ್ಯವನ್ನು ({v}) ಹಲವು ಬಾರಿ ಕಳುಹಿಸಿದೆ.",
 "alEvJump": "ಓದು ಒಮ್ಮೆಲೇ {prev}% ರಿಂದ {v}% ಗೆ ಜಿಗಿದಿದೆ.", "alEvRange": "ಓದು {v} ಸಾಧ್ಯವಿರುವ 0 ರಿಂದ 100% ವ್ಯಾಪ್ತಿಯ ಹೊರಗಿದೆ.",
 "alEvMoist": "ಈಗಿನ ಮಣ್ಣಿನ ತೇವಾಂಶ: {v}% (ನಿಮ್ಮ ಮಿತಿ: {lim}%)", "alEvMoistNow": "ಮಾದರಿ ಬಳಸಿದ ಮಣ್ಣಿನ ತೇವಾಂಶ: {v}%",
 "alEvRainNext": "ಮುಂದಿನ 24 ಗಂಟೆಗಳಲ್ಲಿ ನಿರೀಕ್ಷಿತ ಮಳೆ: {v} ಮಿಮೀ", "alEvRainLimit": "ಮಳೆ {lim} ಮಿಮೀ ಗಿಂತ ಕಡಿಮೆ ಇದ್ದಾಗ ಮಾತ್ರ ಈ ಎಚ್ಚರಿಕೆ ಬರುತ್ತದೆ.",
 "alEvRainPast": "ಕಳೆದ 24 ಗಂಟೆಗಳಲ್ಲಿ ಮಳೆ: {v} ಮಿಮೀ",
 "alEvMl": "ನೀರು ಬೇಕು ಎಂದು AI ಮಾದರಿ {p}% ಖಚಿತವಾಗಿದೆ (ನಿಮ್ಮ ಮಿತಿ: {lim}%)", "alEvMlAmount": "ಸೂಚಿಸಿದ ನೀರು: ಸುಮಾರು {mm} ಮಿಮೀ",
 "alEvTemp": "ಗಾಳಿಯ ಉಷ್ಣತೆ: {v} °C", "alDays": "ದಿನಗಳು", "alHours": "ಗಂಟೆಗಳು",
 "alCritRemind": "ಗಂಭೀರ ಸಮಸ್ಯೆ ಸರಿಯಾಗದಿದ್ದರೆ ಮತ್ತೆ ನೆನಪಿಸಿ (ಗಂಟೆ)",
 "alWarnRemind": "ಎಚ್ಚರಿಕೆ ಸರಿಯಾಗದಿದ್ದರೆ ಮತ್ತೆ ನೆನಪಿಸಿ (ಗಂಟೆ)",
}

PATH = sys.argv[1] if len(sys.argv) > 1 else "app/i18n.ts"
s = open(PATH, encoding="utf-8").read()
if '"alStNew"' in s or "alStNew:" in s:
    print("Already added - nothing to do.")
    sys.exit(0)
parts = s.split("  advNote:")
assert len(parts) == 4, f"expected 3 'advNote:' entries, found {len(parts) - 1}"
out = parts[0]
for d, rest in zip((EN, HI, KN), parts[1:]):
    out += "".join(f"  {k}: {json.dumps(v, ensure_ascii=False)},\n" for k, v in d.items()) + "  advNote:" + rest
open(PATH, "w", encoding="utf-8").write(out)
print(len(EN))
