
const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

// --------------------------------------------------
// SENSOR TYPES AND DETAILS
// --------------------------------------------------

export type SensorType =
  | "soil_moisture"
  | "air_temperature"
  | "air_humidity"
  | "soil_temperature"
  | "rainfall"
  | "soil_ph";

export const SENSOR_DETAILS: Record<
  SensorType,
  {
    label: string;
    unit: string;
    min: number;
    max: number;
  }
> = {
  soil_moisture: {
    label: "Soil moisture",
    unit: "%",
    min: 0,
    max: 100,
  },
  air_temperature: {
    label: "Air temperature",
    unit: "°C",
    min: -20,
    max: 80,
  },
  air_humidity: {
    label: "Air humidity",
    unit: "%",
    min: 0,
    max: 100,
  },
  soil_temperature: {
    label: "Soil temperature",
    unit: "°C",
    min: -10,
    max: 80,
  },
  rainfall: {
    label: "Rainfall",
    unit: "mm",
    min: 0,
    max: 1000,
  },
  soil_ph: {
    label: "Soil pH",
    unit: "pH",
    min: 0,
    max: 14,
  },
};

// --------------------------------------------------
// AUTHENTICATION TYPES
// --------------------------------------------------

export type FarmerInfo = {
  id: number;
  name: string;
  email: string;
  phone?: string | null;
};

export type FarmerRegisterData = {
  name: string;
  email: string;
  phone: string;
  password: string;
};

export type FarmerLoginData = {
  email: string;
  password: string;
};

export type AuthResponse = {
  access_token: string;
  token_type: string;
  farmer: FarmerInfo;
};

// --------------------------------------------------
// FIELD AND SENSOR TYPES
// --------------------------------------------------

export type Sensor = {
  id: number;
  sensor_id: string;
  sensor_type: SensorType;
};

export type RegisteredField = {
  id: number;
  farm_id: number;
  name: string;

  farm_name?: string;
  farmer_name?: string;
  farm_location?: string;

  location?: string;
  area?: number;
  crop_type?: string;
  growth_stage?: string;
  soil_type?: string;

  // Coordinates of the individual field.
  latitude?: number | null;
  longitude?: number | null;

  sensors: Sensor[];
};

// Initial farm registration.
// This creates the farm, first field and first sensor.

export type RegisterFieldData = {
  farm_name: string;
  farm_location: string;

  field_name: string;
  field_location: string;
  field_area: number;

  crop_type: string;
  growth_stage: string;
  soil_type: string;

  sensor_id: string;
  sensor_type: SensorType;

  // Optional field coordinates.
  latitude?: number | null;
  longitude?: number | null;
};

// Adding another field to an existing farm.

export type AdditionalFieldData = {
  field_name: string;
  field_location: string;
  field_area: number;

  crop_type: string;
  growth_stage: string;
  soil_type: string;

  // Optional field coordinates.
  latitude?: number | null;
  longitude?: number | null;
};

// Adding a sensor to an existing field.

export type AdditionalSensorData = {
  sensor_id: string;
  sensor_type: SensorType;
};

// --------------------------------------------------
// FIELD AREA AND GROWTH-STAGE TYPES
// --------------------------------------------------

export type GrowthStage =
  | "Germination"
  | "Seedling"
  | "Vegetative"
  | "Flowering"
  | "Fruiting"
  | "Maturity";

export type FieldAreaUpdate = {
  area: number;
};

export type GrowthStageUpdate = {
  growth_stage: GrowthStage;
};

export type GrowthStageHistory = {
  id: number;
  field_id: number;
  previous_stage: string | null;
  new_stage: string;
  changed_at: string;
};

// --------------------------------------------------
// SENSOR READING TYPES
// --------------------------------------------------

export type SensorReading = {
  id: number;
  sensor_id: string;
  sensor_type: SensorType;

  // IDs allow accurate field-specific filtering.
  field_id: number;
  field_name: string;

  farm_id: number;
  farm_name: string;

  value: number;
  unit: string;

  soil_moisture?: number | null;

  recorded_at: string;
};

export type SaveReadingData = {
  sensor_id: string;
  value: number;
  recorded_at: string;
};

// Actual response returned by POST /readings/.
export type SaveReadingResponse = {
  message: string;
  reading_id: number;
  sensor_type: SensorType;
  value: number;
  unit: string;
};

// --------------------------------------------------
// COMMON API REQUEST FUNCTION
// --------------------------------------------------

async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const token =
    typeof window !== "undefined"
      ? sessionStorage.getItem("krishidhara_token")
      : null;

  const headers = new Headers(options.headers);

  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;

  try {
    response = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...options,
      headers,
    });
  } catch {
    throw new Error(
      "Unable to connect to the backend. Please check whether the FastAPI server is running."
    );
  }

  if (!response.ok) {
    let errorMessage = `Request failed (${response.status}).`;

    try {
      const errorData = await response.json();

      if (typeof errorData.detail === "string") {
        errorMessage = errorData.detail;
      } else if (Array.isArray(errorData.detail)) {
        errorMessage = errorData.detail
          .map((item: { msg?: string }) => item.msg || "Invalid input")
          .join(", ");
      } else if (errorData.message) {
        errorMessage = errorData.message;
      }
    } catch {
      // Keep the default HTTP error message.
    }

    throw new Error(errorMessage);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

// --------------------------------------------------
// AUTHENTICATION SESSION
// --------------------------------------------------

export function saveAuthSession(authResponse: AuthResponse) {
  if (typeof window === "undefined") return;

  sessionStorage.setItem(
    "krishidhara_token",
    authResponse.access_token
  );

  sessionStorage.setItem(
    "krishidhara_farmer",
    JSON.stringify(authResponse.farmer)
  );
}

export function getStoredFarmer(): FarmerInfo | null {
  if (typeof window === "undefined") return null;

  const farmerData = sessionStorage.getItem("krishidhara_farmer");

  if (!farmerData) return null;

  try {
    return JSON.parse(farmerData) as FarmerInfo;
  } catch {
    return null;
  }
}

export function clearAuthSession() {
  if (typeof window === "undefined") return;

  sessionStorage.removeItem("krishidhara_token");
  sessionStorage.removeItem("krishidhara_farmer");
}

// --------------------------------------------------
// FARMER REGISTRATION
// --------------------------------------------------

export async function registerFarmer(
  data: FarmerRegisterData
): Promise<FarmerInfo> {
  return apiRequest<FarmerInfo>("/auth/register", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// --------------------------------------------------
// FARMER LOGIN
// --------------------------------------------------

export async function loginFarmer(
  data: FarmerLoginData
): Promise<AuthResponse> {
  return apiRequest<AuthResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// --------------------------------------------------
// INITIAL FARM, FIELD AND SENSOR REGISTRATION
// --------------------------------------------------

export async function registerField(
  data: RegisterFieldData
): Promise<RegisteredField> {
  return apiRequest<RegisteredField>("/fields/register", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// --------------------------------------------------
// GET ALL FIELDS BELONGING TO THE LOGGED-IN FARMER
// --------------------------------------------------

export async function getFields(): Promise<RegisteredField[]> {
  return apiRequest<RegisteredField[]>("/fields/", {
    method: "GET",
  });
}

// --------------------------------------------------
// ADD ANOTHER FIELD TO AN EXISTING FARM
// --------------------------------------------------

export async function addField(
  farmId: number,
  data: AdditionalFieldData
): Promise<RegisteredField> {
  return apiRequest<RegisteredField>(
    `/fields/${farmId}/add`,
    {
      method: "POST",
      body: JSON.stringify(data),
    }
  );
}

// --------------------------------------------------
// ADD ANOTHER SENSOR TO AN EXISTING FIELD
// --------------------------------------------------

export async function addSensor(
  fieldId: number,
  data: AdditionalSensorData
): Promise<Sensor> {
  return apiRequest<Sensor>(
    `/fields/${fieldId}/sensors`,
    {
      method: "POST",
      body: JSON.stringify(data),
    }
  );
}

// --------------------------------------------------
// SAVE A SENSOR READING
// --------------------------------------------------

export async function saveReading(
  data: SaveReadingData
): Promise<SaveReadingResponse> {
  return apiRequest<SaveReadingResponse>("/readings/", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// --------------------------------------------------
// GET SENSOR READINGS
// --------------------------------------------------

export async function getReadings(): Promise<SensorReading[]> {
  return apiRequest<SensorReading[]>("/readings/", {
    method: "GET",
  });
}

// --------------------------------------------------
// UPDATE FIELD AREA
// --------------------------------------------------

export async function updateFieldArea(
  fieldId: number,
  area: number
): Promise<RegisteredField> {
  return apiRequest<RegisteredField>(
    `/fields/${fieldId}/area`,
    {
      method: "PATCH",
      body: JSON.stringify({ area }),
    }
  );
}

// --------------------------------------------------
// UPDATE CROP GROWTH STAGE
// --------------------------------------------------

export async function updateGrowthStage(
  fieldId: number,
  growthStage: GrowthStage
): Promise<RegisteredField> {
  return apiRequest<RegisteredField>(
    `/fields/${fieldId}/growth-stage`,
    {
      method: "PATCH",
      body: JSON.stringify({
        growth_stage: growthStage,
      }),
    }
  );
}

// --------------------------------------------------
// GET GROWTH-STAGE HISTORY
// --------------------------------------------------

export async function getGrowthStageHistory(
  fieldId: number
): Promise<GrowthStageHistory[]> {
  return apiRequest<GrowthStageHistory[]>(
    `/fields/${fieldId}/growth-stage/history`,
    {
      method: "GET",
    }
  );
}

// --------------------------------------------------
// WEATHER TYPES
// --------------------------------------------------

export type WeatherForecastItem = {
  datetime: string;
  temperature: number;
  humidity: number;
  condition: string;
  rain_probability: number;
  rainfall_mm_3h: number;
};

export type FarmWeather = {
  farm_id: number;
  farm_name: string;
  farm_location: string;

  coordinates: {
    latitude: number;
    longitude: number;
  };

  current_weather: {
    temperature: number;
    feels_like: number;
    humidity: number;
    condition: string;
    wind_speed: number;
    rainfall_mm: number;
  };

  forecast: WeatherForecastItem[];
};

// --------------------------------------------------
// GET FARM WEATHER
// --------------------------------------------------

export async function getFarmWeather(
  farmId: number
): Promise<FarmWeather> {
  return apiRequest<FarmWeather>(`/weather/${farmId}`, {
    method: "GET",
  });
}

// --------------------------------------------------
// IRRIGATION ADVICE (ML MODEL)   — paste at the END of api.ts
// --------------------------------------------------

export type AdviceFactor = {
  key: string;
  value: number;
  unit: string;
  effect: number; // > 0 pushed towards "irrigate", < 0 towards "wait"
  direction: "irrigate" | "wait";
};

export type IrrigationMethod = "drip" | "sprinkler" | "flood";

export type ScheduleSession = {
  start: string; // local time at the field, e.g. 2026-11-29T05:00
  end: string;
  duration_min: number;
  amount_mm: number;
  tags: string[];
};

export type IrrigationSchedule = {
  irrigate: boolean;
  method: IrrigationMethod;
  rate_mm_per_hour: number;
  total_minutes: number;
  today: string;
  sessions: ScheduleSession[];
  notes: string[];
  forecast_used: boolean;
};

export type IrrigationAdvice = {
  schedule?: IrrigationSchedule | null;
  advice_id: number | null;
  factors: AdviceFactor[];
  field_id: number;
  field_name: string;
  irrigation_required: boolean;
  confidence: number;
  recommended_amount_mm: number;
  recommended_litres_per_acre: number;
  reason: string;
};

export async function getIrrigationAdvice(
  fieldId: number,
  overrides: Record<string, number | string> = {}
): Promise<IrrigationAdvice> {
  return apiRequest<IrrigationAdvice>(`/predict/${fieldId}`, {
    method: "POST",
    body: JSON.stringify(overrides),
  });
}

export type AdviceFeedback = "irrigated" | "skipped";

export type AdviceHistoryItem = {
  id: number;
  field_id: number;
  field_name: string;
  created_at: string | null;
  irrigation_required: boolean;
  confidence: number;
  recommended_amount_mm: number;
  reason: string | null;
  soil_moisture: number | null;
  feedback: AdviceFeedback | null;
  followed: boolean | null;
};

export type AdviceHistory = {
  summary: { total: number; answered: number; followed: number };
  items: AdviceHistoryItem[];
};

export async function getAdviceHistory(limit = 6): Promise<AdviceHistory> {
  return apiRequest<AdviceHistory>(`/advice/history?limit=${limit}`);
}

export async function sendAdviceFeedback(
  adviceId: number,
  feedback: AdviceFeedback | null
): Promise<AdviceHistoryItem> {
  return apiRequest<AdviceHistoryItem>(`/advice/${adviceId}/feedback`, {
    method: "POST",
    body: JSON.stringify({ feedback }),
  });
}
// --------------------------------------------------
// MODEL COMPARISON
// --------------------------------------------------

export type ModelScore = {
  key: string;
  name: string;
  accuracy: number;
  f1: number;
  roc_auc: number;
  selected: boolean;
};

export type ModelComparison = {
  trained_at: string;
  train_rows: number;
  test_rows: number;
  split: string;
  models: ModelScore[];
  amount_model: { name: string; mae_mm: number; r2: number };
};

export async function getModelComparison(): Promise<ModelComparison> {
  return apiRequest<ModelComparison>("/model/comparison");
}


// --------------------------------------------------
// INTERACTIVE MONITORING (real data)
// --------------------------------------------------

export type MonitoringPeriod = "24h" | "7d" | "30d";

export type MonitoringSeries = {
  values: (number | null)[];
  unit: string;
  source: string | null;
};

export type FieldMonitoring = {
  field_id: number;
  field_name: string;
  period: MonitoringPeriod;
  bucket: "3h" | "day";
  labels: string[]; // local time at the field, e.g. 2026-11-28T15:00
  series: {
    soil_moisture: MonitoringSeries;
    temperature: MonitoringSeries;
    humidity: MonitoringSeries;
    rainfall: MonitoringSeries;
  };
  weather_available: boolean;
};

export async function getFieldMonitoring(
  fieldId: number,
  period: MonitoringPeriod
): Promise<FieldMonitoring> {
  return apiRequest<FieldMonitoring>(`/monitoring/${fieldId}?period=${period}`);
}


// --------------------------------------------------
// ASK KRISHIDHARA CHATBOT
// --------------------------------------------------

export type ChatTurn = { role: "user" | "bot"; text: string };

export type ChatReply = {
  reply: string;
  reply_english: string;
  intent: "weather" | "irrigate" | "why" | "general";
  field_id: number | null;
  translated: boolean;
  gemini_configured: boolean;
  advice_id?: number | null;
  ask_feedback?: boolean;
  feedback_saved?: boolean;
};

export async function askKrishiDhara(
  message: string,
  language: string,
  history: ChatTurn[],
  pendingAdviceId: number | null = null,
  answer: "yes" | "no" | null = null
): Promise<ChatReply> {
  return apiRequest<ChatReply>("/chat", {
    method: "POST",
    body: JSON.stringify({
      message,
      language,
      history: history.slice(-8),
      pending_advice_id: pendingAdviceId,
      answer,
    }),
  });
}


// --------------------------------------------------
// LANGUAGE (SARVAM AI, called through the backend)
// The Sarvam API key stays on the server in backend/.env.
// --------------------------------------------------

export type LanguageStatus = {
  sarvam_configured: boolean;
  languages: string[];
};

export async function getLanguageStatus(): Promise<LanguageStatus> {
  return apiRequest<LanguageStatus>("/language/status", { method: "GET" });
}

// Translate English sentences into Hindi or Kannada. Results come back in the same order.
export async function translateTexts(
  texts: string[],
  targetLanguage: string
): Promise<string[]> {
  const data = await apiRequest<{ translations: string[] }>(
    "/language/translate",
    {
      method: "POST",
      body: JSON.stringify({
        texts,
        target_language: targetLanguage,
      }),
    }
  );
  return data.translations;
}

// Get spoken audio (base64 MP3) for a sentence.
export async function speakText(
  text: string,
  language: string
): Promise<{ mime_type: string; audio_base64: string }> {
  return apiRequest<{ mime_type: string; audio_base64: string }>(
    "/language/speak",
    {
      method: "POST",
      body: JSON.stringify({ text, language }),
    }
  );
}

// --------------------------------------------------
// ALERTS, NOTIFICATIONS AND REPORTS
// --------------------------------------------------

export type AlertSeverity = "info" | "warning" | "critical";

export type AlertDelivery = {
  channel: "push" | "sms" | "email";
  status: "sent" | "failed" | "skipped";
  code: string; // ok | off | below_min | no_device | no_keys | no_phone | bad_phone | no_email | error
  detail: string | null;
  at: string | null;
};

export type AlertState = "new" | "notified" | "acknowledged" | "resolved";

// The measured facts behind an alert (which ones exist depends on the alert kind).
export type AlertFacts = {
  reason_key?: "stale" | "never" | "flatline" | "jump" | "range";
  hours?: number;
  limit_hours?: number;
  last_reading_at?: string | null;
  last_value?: number | null;
  sensors?: string[];
  value?: number;
  prev?: number;
  moisture?: number;
  limit?: number;
  rain_next?: number;
  rain_past?: number;
  rain_limit?: number;
  probability?: number;
  prob_limit?: number;
  amount_mm?: number | null;
  air_temperature?: number | null;
};

export type AlertItem = {
  id: number;
  field_id: number;
  kind: "drought_risk" | "over_watering" | "sensor_failure" | "ml_water_stress";
  severity: AlertSeverity;
  source: "rule" | "ml";
  title: string;
  message: string;
  texts: Record<string, { title: string; message: string; action?: string; by?: string }>;
  facts: AlertFacts;
  value: number | null;
  threshold: number | null;
  created_at: string;
  acknowledged_at: string | null;
  resolved_at: string | null;
  last_notified_at: string | null;
  last_checked_at: string | null;
  reminder_count: number;
  state: AlertState;
  delivery: AlertDelivery[];
};

export type AlertSettings = {
  field_id: number;
  drought_moisture_pct: number;
  drought_rain_mm: number;
  overwater_moisture_pct: number;
  overwater_rain_mm: number;
  ml_probability: number;
  sensor_stale_hours: number;
  cooldown_minutes: number;
  critical_reminder_hours: number;
  warning_reminder_hours: number;
  push_enabled: boolean;
  sms_enabled: boolean;
  email_enabled: boolean;
  sms_min_severity: AlertSeverity;
  email_min_severity: AlertSeverity;
  sms_phone: string | null;
  supervisor_email: string | null;
  language: "en" | "hi" | "kn";
  sms_template: string | null;
  email_subject_template: string | null;
  email_intro: string | null;
  email_signature: string | null;
  channels_available?: { push: boolean; sms: boolean; email: boolean };
};

export async function getAlerts(fieldId?: number): Promise<AlertItem[]> {
  const q = fieldId ? `?field_id=${fieldId}&limit=30` : "?limit=30";
  return apiRequest<AlertItem[]>(`/alerts/${q}`, { method: "GET" });
}

export type CheckResult = { new_alerts: AlertItem[]; escalated: AlertItem[]; reminded: number; resolved: number; retried: number };

export type CheckAllResult = { checked: number; skipped: number; new: number; escalated: number; reminded: number; resolved: number };

/** Checks every field of the logged-in farmer (used when the app opens or a tab is switched). */
export async function checkAllAlerts(): Promise<CheckAllResult> {
  return apiRequest("/alerts/check-all", { method: "POST" });
}

export async function checkAlertsNow(fieldId: number): Promise<CheckResult> {
  return apiRequest(`/alerts/check/${fieldId}`, { method: "POST" });
}

export async function acknowledgeAlert(alertId: number): Promise<AlertItem> {
  return apiRequest<AlertItem>(`/alerts/${alertId}/ack`, { method: "POST" });
}

export async function getAlertSettings(fieldId: number): Promise<AlertSettings> {
  return apiRequest<AlertSettings>(`/alerts/settings/${fieldId}`, { method: "GET" });
}

export async function saveAlertSettings(
  fieldId: number,
  data: Omit<AlertSettings, "field_id" | "channels_available">
): Promise<AlertSettings> {
  return apiRequest<AlertSettings>(`/alerts/settings/${fieldId}`, {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

export async function getPushPublicKey(): Promise<string | null> {
  const r = await apiRequest<{ public_key: string | null }>("/alerts/push/public-key", { method: "GET" });
  return r.public_key;
}

export async function subscribePush(sub: PushSubscriptionJSON): Promise<void> {
  await apiRequest("/alerts/push/subscribe", { method: "POST", body: JSON.stringify(sub) });
}

export async function unsubscribePush(sub: PushSubscriptionJSON): Promise<void> {
  await apiRequest("/alerts/push/unsubscribe", { method: "POST", body: JSON.stringify(sub) });
}

export async function sendTestAlert(
  fieldId: number,
  channel: "push" | "sms" | "email"
): Promise<{ status: string; detail: string }> {
  return apiRequest(`/alerts/test/${fieldId}/${channel}`, { method: "POST" });
}

/** Sarvam AI: English interface sentences -> Hindi/Kannada. null = could not be translated (keep English). */
export async function translateUiBatch(
  language: "hi" | "kn",
  texts: string[]
): Promise<{ translations: (string | null)[]; pending: number }> {
  return apiRequest("/i18n/batch", { method: "POST", body: JSON.stringify({ language, texts }) });
}

/** Sarvam AI speech-to-text: sends a recorded question and gets the words back. */
export async function transcribeVoice(
  audio: Blob,
  language: "en" | "hi" | "kn" | "unknown"
): Promise<{ text?: string; language?: string; error?: string; detail?: string }> {
  const token = typeof window !== "undefined" ? sessionStorage.getItem("krishidhara_token") : null;
  const form = new FormData();
  form.append("file", audio, audio.type.includes("ogg") ? "voice.ogg" : audio.type.includes("mp4") ? "voice.mp4" : "voice.webm");
  form.append("language", language);
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/voice/transcribe`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: form,
    });
  } catch {
    throw new Error("Unable to connect to the backend. Please check whether the FastAPI server is running.");
  }
  if (!response.ok) throw new Error(`Could not understand the recording (${response.status}).`);
  return response.json();
}

/** Downloads the PDF or CSV field report and hands it to the browser as a file. */
export async function downloadFieldReport(
  fieldId: number,
  format: "pdf" | "csv",
  days: number
): Promise<void> {
  const token = typeof window !== "undefined" ? sessionStorage.getItem("krishidhara_token") : null;
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/reports/${fieldId}?format=${format}&days=${days}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
  } catch {
    throw new Error("Unable to connect to the backend. Please check whether the FastAPI server is running.");
  }
  if (!response.ok) {
    throw new Error(`Could not create the report (${response.status}).`);
  }
  const match = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") || "");
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = match ? match[1] : `krishidhara_report.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}


export type TemplateInfo = {
  variables: Record<string, string>;
  limits: Record<string, number>;
  defaults: { sms_template: string; email_subject_template: string; email_intro: string; email_signature: string };
};
export type TemplatePreview = { sms: string; email_subject: string; email_text: string; email_html: string };

export async function getTemplateInfo(): Promise<TemplateInfo> {
  return apiRequest<TemplateInfo>("/alerts/template-info", { method: "GET" });
}

/** Shows the SMS and email for the wording typed so far (sample numbers, nothing is sent or saved). */
export async function previewTemplates(
  fieldId: number,
  body: { sms_template: string | null; email_subject_template: string | null; email_intro: string | null; email_signature: string | null; language: "en" | "hi" | "kn" }
): Promise<TemplatePreview> {
  return apiRequest<TemplatePreview>(`/alerts/preview/${fieldId}`, { method: "POST", body: JSON.stringify(body) });
}
