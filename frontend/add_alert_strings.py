"""Adds the alert/report labels (English, Hindi, Kannada) to app/i18n.ts.
Run once from the frontend folder:   python add_alert_strings.py"""
import sys
EN = {
 "alEyebrow":"Alerts and reports","alTitle":"Field alerts","alIntro":"Get warned about drought risk, over-watering and sensor problems, by app notification, SMS or email.",
 "alCheckNow":"Check now","alChecking":"Checking...","alNone":"No alerts. Everything looks fine.","alAck":"Got it","alAcked":"Seen",
 "alRule":"Rule","alMl":"AI model","alCritical":"Critical","alWarning":"Warning","alInfo":"Info",
 "alDelivery":"Sent by","alSent":"sent","alFailed":"failed","alSkipped":"not sent",
 "alPush":"App notification","alSms":"SMS","alEmail":"Email",
 "alPushTitle":"Notifications on this phone","alPushOn":"Notifications are ON for this device.","alPushOff":"Notifications are OFF for this device.",
 "alEnablePush":"Turn on notifications","alDisablePush":"Turn off","alPushUnsupported":"This browser does not support notifications.","alPushBlocked":"Notifications are blocked. Allow them in the browser settings.",
 "alPushNoServer":"The server has no notification keys yet.","alTest":"Send test","alTestDone":"Test result",
 "alThresholds":"Alert limits for this field","alDroughtMoist":"Too dry below (soil moisture %)","alDroughtRain":"...and rain expected in 24 h below (mm)",
 "alOverMoist":"Too wet above (soil moisture %)","alOverRain":"Heavy rain level (mm)","alMlProb":"AI model alert at (certainty %)",
 "alStaleHrs":"Sensor silent for (hours)","alCooldown":"Do not repeat the same alert for (minutes)",
 "alChannels":"Where to send alerts","alPushEnable":"App notification","alSmsEnable":"SMS to farmer","alEmailEnable":"Email to supervisor",
 "alSmsMin":"SMS only for","alEmailMin":"Email for","alPhone":"SMS phone number","alPhoneHint":"Leave empty to use your registered number.",
 "alSupEmail":"Supervisor email","alLangLabel":"Language of SMS and notifications","alSave":"Save limits","alSaved":"Saved.",
 "alNotConfigured":"Not set up on the server yet.","alReport":"Field report","alReportIntro":"Download readings, alerts and advice for this field.",
 "alReportDays":"Last (days)","alPdf":"Download PDF","alCsv":"Download CSV","alDownloading":"Preparing...","alReportNote":"Reports are in English.",
}
HI = {
 "alEyebrow":"अलर्ट और रिपोर्ट","alTitle":"खेत के अलर्ट","alIntro":"सूखे का खतरा, ज़्यादा पानी और सेंसर की समस्या के बारे में ऐप नोटिफिकेशन, SMS या ईमेल से चेतावनी पाएँ।",
 "alCheckNow":"अभी जांचें","alChecking":"जांच रहे हैं...","alNone":"कोई अलर्ट नहीं। सब ठीक लग रहा है।","alAck":"समझ गया","alAcked":"देख लिया",
 "alRule":"नियम","alMl":"AI मॉडल","alCritical":"गंभीर","alWarning":"चेतावनी","alInfo":"सूचना",
 "alDelivery":"भेजा गया","alSent":"भेजा","alFailed":"असफल","alSkipped":"नहीं भेजा",
 "alPush":"ऐप नोटिफिकेशन","alSms":"SMS","alEmail":"ईमेल",
 "alPushTitle":"इस फ़ोन पर नोटिफिकेशन","alPushOn":"इस डिवाइस पर नोटिफिकेशन चालू हैं।","alPushOff":"इस डिवाइस पर नोटिफिकेशन बंद हैं।",
 "alEnablePush":"नोटिफिकेशन चालू करें","alDisablePush":"बंद करें","alPushUnsupported":"यह ब्राउज़र नोटिफिकेशन का समर्थन नहीं करता।","alPushBlocked":"नोटिफिकेशन रोके गए हैं। ब्राउज़र सेटिंग में अनुमति दें।",
 "alPushNoServer":"सर्वर पर अभी नोटिफिकेशन कुंजियाँ नहीं हैं।","alTest":"परीक्षण भेजें","alTestDone":"परीक्षण का परिणाम",
 "alThresholds":"इस खेत की अलर्ट सीमाएँ","alDroughtMoist":"इससे कम होने पर सूखा (मिट्टी की नमी %)","alDroughtRain":"...और 24 घंटे में बारिश इससे कम (मिमी)",
 "alOverMoist":"इससे ज़्यादा होने पर अधिक गीला (मिट्टी की नमी %)","alOverRain":"भारी बारिश का स्तर (मिमी)","alMlProb":"AI मॉडल अलर्ट कब (निश्चितता %)",
 "alStaleHrs":"सेंसर चुप रहे (घंटे)","alCooldown":"एक ही अलर्ट दोबारा न भेजें (मिनट)",
 "alChannels":"अलर्ट कहाँ भेजें","alPushEnable":"ऐप नोटिफिकेशन","alSmsEnable":"किसान को SMS","alEmailEnable":"सुपरवाइज़र को ईमेल",
 "alSmsMin":"SMS केवल","alEmailMin":"ईमेल","alPhone":"SMS फ़ोन नंबर","alPhoneHint":"खाली छोड़ें तो पंजीकृत नंबर इस्तेमाल होगा।",
 "alSupEmail":"सुपरवाइज़र का ईमेल","alLangLabel":"SMS और नोटिफिकेशन की भाषा","alSave":"सीमाएँ सहेजें","alSaved":"सहेजा गया।",
 "alNotConfigured":"सर्वर पर अभी सेट नहीं है।","alReport":"खेत की रिपोर्ट","alReportIntro":"इस खेत की रीडिंग, अलर्ट और सलाह डाउनलोड करें।",
 "alReportDays":"पिछले (दिन)","alPdf":"PDF डाउनलोड","alCsv":"CSV डाउनलोड","alDownloading":"तैयार हो रहा है...","alReportNote":"रिपोर्ट अंग्रेज़ी में हैं।",
}
KN = {
 "alEyebrow":"ಎಚ್ಚರಿಕೆ ಮತ್ತು ವರದಿ","alTitle":"ಹೊಲದ ಎಚ್ಚರಿಕೆಗಳು","alIntro":"ಬರದ ಅಪಾಯ, ಹೆಚ್ಚು ನೀರು ಮತ್ತು ಸೆನ್ಸರ್ ಸಮಸ್ಯೆಗಳ ಬಗ್ಗೆ ಆ್ಯಪ್ ನೋಟಿಫಿಕೇಶನ್, SMS ಅಥವಾ ಇಮೇಲ್ ಮೂಲಕ ಎಚ್ಚರಿಕೆ ಪಡೆಯಿರಿ.",
 "alCheckNow":"ಈಗ ಪರಿಶೀಲಿಸಿ","alChecking":"ಪರಿಶೀಲಿಸುತ್ತಿದೆ...","alNone":"ಯಾವುದೇ ಎಚ್ಚರಿಕೆ ಇಲ್ಲ. ಎಲ್ಲವೂ ಸರಿಯಾಗಿದೆ.","alAck":"ಅರ್ಥವಾಯಿತು","alAcked":"ನೋಡಿದೆ",
 "alRule":"ನಿಯಮ","alMl":"AI ಮಾದರಿ","alCritical":"ಗಂಭೀರ","alWarning":"ಎಚ್ಚರಿಕೆ","alInfo":"ಮಾಹಿತಿ",
 "alDelivery":"ಕಳುಹಿಸಿದ್ದು","alSent":"ಕಳುಹಿಸಲಾಗಿದೆ","alFailed":"ವಿಫಲ","alSkipped":"ಕಳುಹಿಸಿಲ್ಲ",
 "alPush":"ಆ್ಯಪ್ ನೋಟಿಫಿಕೇಶನ್","alSms":"SMS","alEmail":"ಇಮೇಲ್",
 "alPushTitle":"ಈ ಫೋನ್‌ನಲ್ಲಿ ನೋಟಿಫಿಕೇಶನ್","alPushOn":"ಈ ಸಾಧನದಲ್ಲಿ ನೋಟಿಫಿಕೇಶನ್ ಆನ್ ಇದೆ.","alPushOff":"ಈ ಸಾಧನದಲ್ಲಿ ನೋಟಿಫಿಕೇಶನ್ ಆಫ್ ಇದೆ.",
 "alEnablePush":"ನೋಟಿಫಿಕೇಶನ್ ಆನ್ ಮಾಡಿ","alDisablePush":"ಆಫ್ ಮಾಡಿ","alPushUnsupported":"ಈ ಬ್ರೌಸರ್ ನೋಟಿಫಿಕೇಶನ್ ಬೆಂಬಲಿಸುವುದಿಲ್ಲ.","alPushBlocked":"ನೋಟಿಫಿಕೇಶನ್ ನಿರ್ಬಂಧಿಸಲಾಗಿದೆ. ಬ್ರೌಸರ್ ಸೆಟ್ಟಿಂಗ್‌ನಲ್ಲಿ ಅನುಮತಿಸಿ.",
 "alPushNoServer":"ಸರ್ವರ್‌ನಲ್ಲಿ ಇನ್ನೂ ನೋಟಿಫಿಕೇಶನ್ ಕೀಗಳಿಲ್ಲ.","alTest":"ಪರೀಕ್ಷೆ ಕಳುಹಿಸಿ","alTestDone":"ಪರೀಕ್ಷೆಯ ಫಲಿತಾಂಶ",
 "alThresholds":"ಈ ಹೊಲದ ಎಚ್ಚರಿಕೆ ಮಿತಿಗಳು","alDroughtMoist":"ಇದಕ್ಕಿಂತ ಕಡಿಮೆ ಇದ್ದರೆ ಒಣ (ಮಣ್ಣಿನ ತೇವಾಂಶ %)","alDroughtRain":"...ಮತ್ತು 24 ಗಂಟೆಯಲ್ಲಿ ಮಳೆ ಇದಕ್ಕಿಂತ ಕಡಿಮೆ (ಮಿಮೀ)",
 "alOverMoist":"ಇದಕ್ಕಿಂತ ಹೆಚ್ಚಿದ್ದರೆ ಹೆಚ್ಚು ಒದ್ದೆ (ಮಣ್ಣಿನ ತೇವಾಂಶ %)","alOverRain":"ಭಾರೀ ಮಳೆಯ ಮಟ್ಟ (ಮಿಮೀ)","alMlProb":"AI ಮಾದರಿ ಎಚ್ಚರಿಕೆ ಯಾವಾಗ (ಖಚಿತತೆ %)",
 "alStaleHrs":"ಸೆನ್ಸರ್ ಮೌನ (ಗಂಟೆ)","alCooldown":"ಅದೇ ಎಚ್ಚರಿಕೆ ಮತ್ತೆ ಕಳುಹಿಸಬೇಡಿ (ನಿಮಿಷ)",
 "alChannels":"ಎಚ್ಚರಿಕೆ ಎಲ್ಲಿಗೆ ಕಳುಹಿಸಬೇಕು","alPushEnable":"ಆ್ಯಪ್ ನೋಟಿಫಿಕೇಶನ್","alSmsEnable":"ರೈತರಿಗೆ SMS","alEmailEnable":"ಮೇಲ್ವಿಚಾರಕರಿಗೆ ಇಮೇಲ್",
 "alSmsMin":"SMS ಕೇವಲ","alEmailMin":"ಇಮೇಲ್","alPhone":"SMS ಫೋನ್ ಸಂಖ್ಯೆ","alPhoneHint":"ಖಾಲಿ ಬಿಟ್ಟರೆ ನೋಂದಾಯಿತ ಸಂಖ್ಯೆ ಬಳಸಲಾಗುತ್ತದೆ.",
 "alSupEmail":"ಮೇಲ್ವಿಚಾರಕರ ಇಮೇಲ್","alLangLabel":"SMS ಮತ್ತು ನೋಟಿಫಿಕೇಶನ್ ಭಾಷೆ","alSave":"ಮಿತಿಗಳನ್ನು ಉಳಿಸಿ","alSaved":"ಉಳಿಸಲಾಗಿದೆ.",
 "alNotConfigured":"ಸರ್ವರ್‌ನಲ್ಲಿ ಇನ್ನೂ ಸೆಟ್ ಆಗಿಲ್ಲ.","alReport":"ಹೊಲದ ವರದಿ","alReportIntro":"ಈ ಹೊಲದ ಓದುಗಳು, ಎಚ್ಚರಿಕೆಗಳು ಮತ್ತು ಸಲಹೆ ಡೌನ್‌ಲೋಡ್ ಮಾಡಿ.",
 "alReportDays":"ಕಳೆದ (ದಿನಗಳು)","alPdf":"PDF ಡೌನ್‌ಲೋಡ್","alCsv":"CSV ಡೌನ್‌ಲೋಡ್","alDownloading":"ತಯಾರಾಗುತ್ತಿದೆ...","alReportNote":"ವರದಿಗಳು ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿವೆ.",
}
import json
PATH = sys.argv[1] if len(sys.argv) > 1 else 'app/i18n.ts'
s=open(PATH,encoding='utf-8').read()
if 'alEyebrow' in s:
    print('Already added - nothing to do.'); sys.exit(0)
parts=s.split("  advNote:")
assert len(parts)==4, len(parts)
out=parts[0]
for d,rest in zip((EN,HI,KN),parts[1:]):
    block="".join(f"  {k}: {json.dumps(v,ensure_ascii=False)},\n" for k,v in d.items())
    out+=block+"  advNote:"+rest
open(PATH,'w',encoding='utf-8').write(out)
assert set(EN)==set(HI)==set(KN)
print(len(EN))
