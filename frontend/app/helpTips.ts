// Short "what does this mean?" help texts for the (?) buttons, in the three app languages.
import type { LanguageName } from "./i18n";

export type TipId = "chartMoisture" | "chartTemp" | "chartHumidity" | "chartRain" | "confidence" | "feedback" | "method" | "statusCards" | "waterUse" | "alertLevels";

export const TIPS: Record<TipId, Record<LanguageName, string>> = {
  chartMoisture: {
    English: "How wet the soil is. A falling line means the soil is drying and water may be needed soon. Gaps mean no reading was received.",
    Hindi: "मिट्टी में कितनी नमी है। लाइन नीचे जाए तो मिट्टी सूख रही है और जल्द सिंचाई की ज़रूरत पड़ सकती है। खाली जगह का मतलब उस समय कोई रीडिंग नहीं आई।",
    Kannada: "ಮಣ್ಣಿನಲ್ಲಿ ಎಷ್ಟು ತೇವಾಂಶವಿದೆ. ರೇಖೆ ಕೆಳಗೆ ಹೋದರೆ ಮಣ್ಣು ಒಣಗುತ್ತಿದೆ, ಶೀಘ್ರದಲ್ಲೇ ನೀರು ಬೇಕಾಗಬಹುದು. ಖಾಲಿ ಜಾಗ ಎಂದರೆ ಆ ಸಮಯದಲ್ಲಿ ರೀಡಿಂಗ್ ಬಂದಿಲ್ಲ.",
  },
  chartTemp: {
    English: "Air temperature at your field. Hot days dry the soil faster, so the crop needs more water.",
    Hindi: "आपके खेत की हवा का तापमान। गर्म दिनों में मिट्टी जल्दी सूखती है, इसलिए फसल को ज़्यादा पानी चाहिए।",
    Kannada: "ನಿಮ್ಮ ಹೊಲದ ಗಾಳಿಯ ಉಷ್ಣಾಂಶ. ಬಿಸಿ ದಿನಗಳಲ್ಲಿ ಮಣ್ಣು ಬೇಗ ಒಣಗುತ್ತದೆ, ಆದ್ದರಿಂದ ಬೆಳೆಗೆ ಹೆಚ್ಚು ನೀರು ಬೇಕು.",
  },
  chartHumidity: {
    English: "How much moisture is in the air. Low humidity makes water evaporate faster from soil and leaves.",
    Hindi: "हवा में कितनी नमी है। कम नमी होने पर मिट्टी और पत्तियों से पानी जल्दी उड़ता है।",
    Kannada: "ಗಾಳಿಯಲ್ಲಿ ಎಷ್ಟು ತೇವಾಂಶವಿದೆ. ಕಡಿಮೆ ತೇವಾಂಶವಿದ್ದರೆ ಮಣ್ಣು ಮತ್ತು ಎಲೆಗಳಿಂದ ನೀರು ಬೇಗ ಆವಿಯಾಗುತ್ತದೆ.",
  },
  chartRain: {
    English: "Rain in millimetres. Each bar is the rain in that period. If enough rain has fallen or is coming, you can skip irrigation.",
    Hindi: "बारिश मिलीमीटर में। हर पट्टी उस समय की बारिश है। अगर काफ़ी बारिश हो चुकी है या होने वाली है, तो सिंचाई छोड़ सकते हैं।",
    Kannada: "ಮಳೆ ಮಿಲಿಮೀಟರ್‌ನಲ್ಲಿ. ಪ್ರತಿ ಪಟ್ಟಿಯು ಆ ಅವಧಿಯ ಮಳೆ. ಸಾಕಷ್ಟು ಮಳೆ ಬಿದ್ದಿದ್ದರೆ ಅಥವಾ ಬರುವುದಿದ್ದರೆ ನೀರಾವರಿ ಬಿಡಬಹುದು.",
  },
  confidence: {
    English: "How sure the system is about this advice. Higher is more certain. If it is low, check the field yourself too.",
    Hindi: "सिस्टम को इस सलाह पर कितना भरोसा है। जितना ज़्यादा, उतना पक्का। कम हो तो खेत खुद भी देख लें।",
    Kannada: "ಈ ಸಲಹೆಯ ಬಗ್ಗೆ ವ್ಯವಸ್ಥೆಗೆ ಎಷ್ಟು ವಿಶ್ವಾಸವಿದೆ. ಹೆಚ್ಚಿದ್ದರೆ ಹೆಚ್ಚು ಖಚಿತ. ಕಡಿಮೆ ಇದ್ದರೆ ನೀವೇ ಹೊಲವನ್ನು ಪರಿಶೀಲಿಸಿ.",
  },
  feedback: {
    English: "Tell us what you really did. This helps check how often the advice is followed and improves future advice.",
    Hindi: "बताइए आपने असल में क्या किया। इससे पता चलता है कि सलाह कितनी बार मानी गई और आगे की सलाह बेहतर होती है।",
    Kannada: "ನೀವು ನಿಜವಾಗಿ ಏನು ಮಾಡಿದ್ದೀರಿ ಎಂದು ಹೇಳಿ. ಇದರಿಂದ ಸಲಹೆಯನ್ನು ಎಷ್ಟು ಬಾರಿ ಪಾಲಿಸಲಾಗಿದೆ ಎಂದು ತಿಳಿಯುತ್ತದೆ ಮತ್ತು ಮುಂದಿನ ಸಲಹೆ ಉತ್ತಮವಾಗುತ್ತದೆ.",
  },
  method: {
    English: "How you water the field. Drip is slow and saves water, sprinkler is medium, flood is fast. It sets how long each watering runs.",
    Hindi: "आप खेत में पानी कैसे देते हैं। ड्रिप धीमा है और पानी बचाता है, स्प्रिंकलर मध्यम, बाढ़ विधि तेज़। इसी से तय होता है कि हर बार कितनी देर पानी चलेगा।",
    Kannada: "ನೀವು ಹೊಲಕ್ಕೆ ಹೇಗೆ ನೀರು ಹಾಯಿಸುತ್ತೀರಿ. ಹನಿ ನೀರಾವರಿ ನಿಧಾನ ಮತ್ತು ನೀರು ಉಳಿಸುತ್ತದೆ, ಸಿಂಪರಣೆ ಮಧ್ಯಮ, ಪ್ರವಾಹ ವೇಗ. ಪ್ರತಿ ಬಾರಿ ನೀರು ಎಷ್ಟು ಹೊತ್ತು ಹರಿಯಬೇಕು ಎಂದು ಇದರಿಂದ ನಿರ್ಧಾರವಾಗುತ್ತದೆ.",
  },
  statusCards: {
    English: "Green is good. Yellow means the soil is getting dry, so keep watch. Red means it is very dry (below 25%) or too wet (above 85%).",
    Hindi: "हरा मतलब ठीक है। पीला मतलब मिट्टी सूख रही है, नज़र रखें। लाल मतलब बहुत सूखी (25% से कम) या बहुत गीली (85% से ज़्यादा)।",
    Kannada: "ಹಸಿರು ಎಂದರೆ ಚೆನ್ನಾಗಿದೆ. ಹಳದಿ ಎಂದರೆ ಮಣ್ಣು ಒಣಗುತ್ತಿದೆ, ಗಮನಿಸಿ. ಕೆಂಪು ಎಂದರೆ ತುಂಬಾ ಒಣ (25% ಕ್ಕಿಂತ ಕಡಿಮೆ) ಅಥವಾ ತುಂಬಾ ತೇವ (85% ಕ್ಕಿಂತ ಹೆಚ್ಚು).",
  },
  waterUse: {
    English: "Each day shows how much water was advised, and how much you said you applied by pressing “I irrigated”. Use it to see if you are using more or less water over time.",
    Hindi: "हर दिन दिखता है कि कितना पानी सुझाया गया और “मैंने सिंचाई की” दबाकर आपने कितना बताया। इससे समय के साथ पानी का उपयोग देख सकते हैं।",
    Kannada: "ಪ್ರತಿದಿನ ಎಷ್ಟು ನೀರು ಸೂಚಿಸಲಾಗಿದೆ ಮತ್ತು “ನಾನು ನೀರುಣಿಸಿದೆ” ಒತ್ತಿ ನೀವು ಎಷ್ಟು ಹಾಕಿದ್ದೀರಿ ಎಂದು ತೋರಿಸುತ್ತದೆ. ಕಾಲಕ್ರಮೇಣ ನೀರಿನ ಬಳಕೆ ಹೆಚ್ಚೋ ಕಡಿಮೆಯೋ ನೋಡಬಹುದು.",
  },
  alertLevels: {
    English: "Red (critical) needs action now. Yellow (warning) needs attention soon. Blue (info) is for your knowledge. Press “Got it” when you have seen an alert.",
    Hindi: "लाल (गंभीर) पर अभी कार्रवाई करें। पीला (चेतावनी) पर जल्द ध्यान दें। नीला (सूचना) सिर्फ़ जानकारी के लिए है। अलर्ट देख लेने पर “समझ गया” दबाएँ।",
    Kannada: "ಕೆಂಪು (ತೀವ್ರ) ಈಗಲೇ ಕ್ರಮ ಬೇಕು. ಹಳದಿ (ಎಚ್ಚರಿಕೆ) ಶೀಘ್ರ ಗಮನ ಬೇಕು. ನೀಲಿ (ಮಾಹಿತಿ) ತಿಳಿದುಕೊಳ್ಳಲು ಮಾತ್ರ. ಅಲರ್ಟ್ ನೋಡಿದ ಮೇಲೆ “ಅರ್ಥವಾಯಿತು” ಒತ್ತಿ.",
  },
};
