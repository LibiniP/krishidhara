// Small trilingual text for the status cards and the water-use chart (kept out of i18n.ts on purpose).
import type { LanguageName } from "./i18n";

type Lang3 = Record<LanguageName, string>;
const T = (en: string, hi: string, kn: string): Lang3 => ({ English: en, Hindi: hi, Kannada: kn });

export const TEXT = {
  statusTitle: T("Field status now", "खेतों की अभी की स्थिति", "ಹೊಲಗಳ ಈಗಿನ ಸ್ಥಿತಿ"),
  dry: T("Dry – water soon", "सूखा – जल्द पानी दें", "ಒಣ – ಶೀಘ್ರ ನೀರು ಕೊಡಿ"),
  watch: T("Getting dry – keep watch", "सूख रहा है – नज़र रखें", "ಒಣಗುತ್ತಿದೆ – ಗಮನಿಸಿ"),
  good: T("Good", "ठीक है", "ಚೆನ್ನಾಗಿದೆ"),
  wet: T("Too wet – do not water", "बहुत गीला – पानी न दें", "ತುಂಬಾ ತೇವ – ನೀರು ಕೊಡಬೇಡಿ"),
  none: T("No recent reading", "हाल की कोई रीडिंग नहीं", "ಇತ್ತೀಚಿನ ರೀಡಿಂಗ್ ಇಲ್ಲ"),
  moisture: T("Soil moisture", "मिट्टी की नमी", "ಮಣ್ಣಿನ ತೇವಾಂಶ"),
  loading: T("Loading…", "लोड हो रहा है…", "ಲೋಡ್ ಆಗುತ್ತಿದೆ…"),
  waterTitle: T("Water use", "पानी का उपयोग", "ನೀರಿನ ಬಳಕೆ"),
  waterIntro: T("Water advised and water you confirmed using, per day.", "रोज़ कितना पानी सुझाया गया और कितना आपने पुष्टि करके दिया।", "ಪ್ರತಿದಿನ ಸೂಚಿಸಿದ ನೀರು ಮತ್ತು ನೀವು ದೃಢಪಡಿಸಿದ ನೀರು."),
  advised: T("Advised", "सुझाया गया", "ಸೂಚಿಸಿದ"),
  applied: T("You irrigated", "आपने सिंचाई की", "ನೀವು ನೀರು ಹಾಯಿಸಿದ್ದು"),
  week: T("7 days", "7 दिन", "7 ದಿನ"),
  month: T("4 weeks", "4 सप्ताह", "4 ವಾರ"),
  total: T("Total", "कुल", "ಒಟ್ಟು"),
  waterEmpty: T("No irrigation advice yet. Get advice in the section above, then answer “What did you do?”.", "अभी कोई सिंचाई सलाह नहीं है। ऊपर के भाग से सलाह लें और “आपने क्या किया?” का जवाब दें।", "ಇನ್ನೂ ನೀರಾವರಿ ಸಲಹೆ ಇಲ್ಲ. ಮೇಲಿನ ಭಾಗದಲ್ಲಿ ಸಲಹೆ ಪಡೆದು “ನೀವು ಏನು ಮಾಡಿದಿರಿ?” ಎಂದು ಉತ್ತರಿಸಿ."),
  waterError: T("Could not load water use.", "पानी का उपयोग लोड नहीं हो सका।", "ನೀರಿನ ಬಳಕೆ ಲೋಡ್ ಆಗಲಿಲ್ಲ."),
  weekOf: T("Week of", "सप्ताह की शुरुआत", "ವಾರದ ಆರಂಭ"),
};
