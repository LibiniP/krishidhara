"use client";

import { useEffect, useState } from "react";
import MonitoringSection from "./MonitoringSection";
import IrrigationAdvicePanel from "./IrrigationAdvice";
import ChatBot from "./ChatBot";
import WeatherPanel from "./WeatherPanel";
import LanguageSelector from "./LanguageSelector";
import AlertControls from "./AlertControls";
import { BrandMark, FieldPatchwork, InteractiveField, SoilGauge } from "./FieldArt";
import { LANGUAGES, LANGUAGE_STORAGE_KEY, isLanguage, translations } from "./i18n";
import type { LanguageName } from "./i18n";
import BottomNav from "./BottomNav";
import type { TabId } from "./BottomNav";
import AlertsPanel from "./AlertsPanel";
import { useSarvamStrings } from "./sarvamUi";
import ViewToggle from "./ViewToggle";


import {
  registerFarmer as registerFarmerApi,
  loginFarmer as loginFarmerApi,
  saveAuthSession,
  getStoredFarmer,
  clearAuthSession,
  registerField,
  getFields,
  saveReading,
  getReadings,
  addField,
  addSensor,
  updateFieldArea,
  updateGrowthStage,
  getGrowthStageHistory,
  getFarmWeather,
  SENSOR_DETAILS,
} from "./api";

import type {
  RegisteredField,
  SensorReading,
  SensorType,
  GrowthStage,
  GrowthStageHistory,
  FarmWeather,
} from "./api";

// Exactly the eight crop categories in the ML training data. The names must match the model.
const CROP_OPTIONS = [
  "Cotton",
  "Fruits",
  "Sugarcane",
  "Wheat",
  "Rice",
  "Other",
  "Maize",
  "Vegetables",
] as const;

type Screen = "welcome" | "register" | "farm" | "login" | "dashboard";

type Farmer = {
  name: string;
  email: string;
  phone: string;
  password: string;
};

type Farm = {
  name: string;
  location: string;
  fieldName: string;
  fieldLocation: string;
  latitude: string;
  longitude: string;
  area: string;
  crop: string;
  growthStage: string;
  soil: string;
  sensorId: string;
  sensorType: SensorType;
};

type AdditionalFieldForm = {
  fieldName: string;
  fieldLocation: string;
  latitude: string;
  longitude: string;
  area: string;
  crop: string;
  growthStage: string;
  soil: string;
};

type AdditionalSensorForm = {
  sensorId: string;
  sensorType: SensorType;
};

const GROWTH_STAGES: GrowthStage[] = [
  "Germination",
  "Seedling",
  "Vegetative",
  "Flowering",
  "Fruiting",
  "Maturity",
];

const initialFarm: Farm = {
  name: "",
  location: "",
  fieldName: "",
  fieldLocation: "",
  latitude: "",
  longitude: "",
  area: "",
  crop: "",
  growthStage: "",
  soil: "",
  sensorId: "",
  sensorType: "soil_moisture",
};

const initialAdditionalField: AdditionalFieldForm = {
  fieldName: "",
  fieldLocation: "",
  latitude: "",
  longitude: "",
  area: "",
  crop: "",
  growthStage: "",
  soil: "",
};

const initialAdditionalSensor: AdditionalSensorForm = {
  sensorId: "",
  sensorType: "soil_moisture",
};

export default function Home() {
  const [screen, setScreen] = useState<Screen>("welcome");
  const [language, setLanguage] = useState<LanguageName>("English");

  // Which section of the dashboard is open (bottom navigation)
  const [tab, setTabState] = useState<TabId>("home");
  function setTab(next: TabId) {
    setTabState(next);
    window.scrollTo({ top: 0 });
  }
  const [showLoginPassword, setShowLoginPassword] = useState(false);
  const [capsOn, setCapsOn] = useState(false);

  const [farmer, setFarmer] = useState<Farmer>({
    name: "",
    email: "",
    phone: "",
    password: "",
  });

  const [farm, setFarm] = useState<Farm>(initialFarm);

  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");

  const [fields, setFields] = useState<RegisteredField[]>([]);
  const [readings, setReadings] = useState<SensorReading[]>([]);

  // Weather state
  const [weather, setWeather] = useState<FarmWeather | null>(null);
  const [weatherLoading, setWeatherLoading] = useState(false);
  const [weatherError, setWeatherError] = useState("");
  const [weatherUpdatedAt, setWeatherUpdatedAt] = useState("");

  const [selectedSensor, setSelectedSensor] = useState("");
  const [readingValue, setReadingValue] = useState("");
  const [recordedAt, setRecordedAt] = useState("");

  // Add-field form state
  const [showAddField, setShowAddField] = useState(false);
  const [additionalField, setAdditionalField] =
    useState<AdditionalFieldForm>(initialAdditionalField);

  // Add-sensor form state
  const [showAddSensorFor, setShowAddSensorFor] =
    useState<number | null>(null);
  const [additionalSensor, setAdditionalSensor] =
    useState<AdditionalSensorForm>(initialAdditionalSensor);

  // Edit field area state
  const [editingAreaFor, setEditingAreaFor] =
    useState<number | null>(null);
  const [editedArea, setEditedArea] = useState("");

  // Growth-stage update state
  const [selectedGrowthStages, setSelectedGrowthStages] =
    useState<Record<number, GrowthStage>>({});

  // Growth-stage history state
  const [historyForField, setHistoryForField] =
    useState<number | null>(null);
  const [growthHistory, setGrowthHistory] =
    useState<GrowthStageHistory[]>([]);

  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useSarvamStrings(language);
  const t = translations[language];

    // Success messages (for example "Login successful") hide themselves after 5 seconds.
  useEffect(() => {
    if (!message) return;
    const timer = setTimeout(() => setMessage(""), 5000);
    return () => clearTimeout(timer);
  }, [message]);

  // Remember the chosen language and tell the browser which language the page is in.
  function changeLanguage(value: string) {
    if (!isLanguage(value)) return;
    setLanguage(value);
    try {
      localStorage.setItem(LANGUAGE_STORAGE_KEY, value);
    } catch {
      // storage can be blocked; the choice then lasts until the page is closed
    }
  }

  useEffect(() => {
    try {
      const saved = localStorage.getItem(LANGUAGE_STORAGE_KEY);
      // eslint-disable-next-line react-hooks/set-state-in-effect
      if (isLanguage(saved)) setLanguage(saved);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    document.documentElement.lang =
      LANGUAGES.find((item) => item.name === language)?.htmlLang ?? "en";
  }, [language]);

  function showMessage(text: string) {
    setMessage(text);
    setError("");
  }

  function showError(text: string) {
    setError(text);
    setMessage("");
  }

  // Validate optional field GPS coordinates.
  // Both coordinates must be supplied together or both left empty.
  function validateCoordinates(
    latitudeText: string,
    longitudeText: string
  ): { valid: boolean; latitude: number | null; longitude: number | null } {
    const hasLatitude = latitudeText.trim() !== "";
    const hasLongitude = longitudeText.trim() !== "";

    if (hasLatitude !== hasLongitude) {
      showError(
        "Please enter both latitude and longitude, or leave both empty."
      );

      return { valid: false, latitude: null, longitude: null };
    }

    if (!hasLatitude && !hasLongitude) {
      return { valid: true, latitude: null, longitude: null };
    }

    const latitude = Number(latitudeText);
    const longitude = Number(longitudeText);

    if (
      !Number.isFinite(latitude) ||
      latitude < -90 ||
      latitude > 90 ||
      !Number.isFinite(longitude) ||
      longitude < -180 ||
      longitude > 180
    ) {
      showError(
        "Enter valid GPS coordinates. Latitude: -90 to 90; longitude: -180 to 180."
      );

      return { valid: false, latitude: null, longitude: null };
    }

    return { valid: true, latitude, longitude };
  }

  // LOAD FARM, SENSOR READINGS AND WEATHER
  async function loadData() {
    try {
      const [fieldData, readingData] = await Promise.all([
        getFields(),
        getReadings(),
      ]);

      setFields(fieldData);
      setReadings(readingData);
      setError("");

      const farmId = fieldData[0]?.farm_id;

      if (!farmId) {
        setWeather(null);
        setWeatherLoading(false);
        setWeatherError("No registered farm found.");
        return;
      }

      setWeatherLoading(true);
      setWeatherError("");

      try {
        const weatherData = await getFarmWeather(farmId);

        setWeather(weatherData);
        setWeatherUpdatedAt(
          new Date().toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
          })
        );
      } catch (weatherErr) {
        setWeather(null);

        setWeatherError(
          weatherErr instanceof Error
            ? weatherErr.message
            : "Unable to load weather information."
        );
      } finally {
        setWeatherLoading(false);
      }
    } catch (err) {
      showError(
        err instanceof Error
          ? err.message
          : "Unable to load backend data."
      );
    }
  }

  // RESTORE LOGIN SESSION
  useEffect(() => {
    const savedFarmer = getStoredFarmer();

    if (savedFarmer) {
      setFarmer({
        name: savedFarmer.name,
        email: savedFarmer.email,
        phone: savedFarmer.phone || "",
        password: "",
      });

      setScreen("dashboard");
      loadData();
    }

    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // CREATE FARMER ACCOUNT
  async function registerFarmer(
    e: React.FormEvent<HTMLFormElement>
  ) {
    e.preventDefault();

    setLoading(true);
    setError("");
    setMessage("");

    if (farmer.password.length < 8) {
      showError("Password must contain at least 8 characters.");
      setLoading(false);
      return;
    }

    try {
      await registerFarmerApi({
        name: farmer.name.trim(),
        phone: farmer.phone.trim(),
        email: farmer.email.trim(),
        password: farmer.password,
      });

      const authResponse = await loginFarmerApi({
        email: farmer.email.trim(),
        password: farmer.password,
      });

      saveAuthSession(authResponse);

      setFarmer({
        ...farmer,
        name: authResponse.farmer.name,
        email: authResponse.farmer.email,
        phone: authResponse.farmer.phone || farmer.phone,
        password: "",
      });

      setFarm(initialFarm);
      setScreen("farm");

      showMessage("Account created successfully!");
    } catch (err) {
      showError(
        err instanceof Error
          ? err.message
          : "Account registration failed."
      );
    } finally {
      setLoading(false);
    }
  }

  // REGISTER INITIAL FARM, FIELD AND SENSOR
  async function registerFarm(
    e: React.FormEvent<HTMLFormElement>
  ) {
    e.preventDefault();

    setLoading(true);
    setMessage("");
    setError("");

    const coordinates = validateCoordinates(
      farm.latitude,
      farm.longitude
    );

    if (!coordinates.valid) {
      setLoading(false);
      return;
    }

    try {
      await registerField({
        farm_name: farm.name.trim(),
        farm_location: farm.location.trim(),
        field_name: farm.fieldName.trim(),
        field_location: farm.fieldLocation.trim(),
        field_area: Number(farm.area),
        crop_type: farm.crop,
        growth_stage: farm.growthStage,
        soil_type: farm.soil,
        sensor_id: farm.sensorId.trim(),
        sensor_type: farm.sensorType,
        latitude: coordinates.latitude,
        longitude: coordinates.longitude,
      });

      await loadData();

      showMessage("Your farm has been registered successfully!");
      setScreen("dashboard");
    } catch (err) {
      showError(
        err instanceof Error
          ? err.message
          : "Farm registration failed."
      );
    } finally {
      setLoading(false);
    }
  }

  // LOGIN
  async function login(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();

    setLoading(true);
    setError("");
    setMessage("");

    try {
      const authResponse = await loginFarmerApi({
        email: loginEmail.trim(),
        password: loginPassword,
      });

      saveAuthSession(authResponse);

      setFarmer({
        name: authResponse.farmer.name,
        email: authResponse.farmer.email,
        phone: authResponse.farmer.phone || "",
        password: "",
      });

      setLoginPassword("");
      setScreen("dashboard");

      await loadData();

      showMessage("Login successful. Welcome back!");
    } catch (err) {
      showError(
        err instanceof Error
          ? err.message
          : "Login failed. Please check your credentials."
      );
    } finally {
      setLoading(false);
    }
  }

  // LOGOUT
  function logout() {
    clearAuthSession();
    setTabState("home");

    setScreen("welcome");

    setFarmer({
      name: "",
      email: "",
      phone: "",
      password: "",
    });

    setFarm(initialFarm);
    setFields([]);
    setReadings([]);

    setWeather(null);
    setWeatherLoading(false);
    setWeatherError("");
    setWeatherUpdatedAt("");

    setSelectedSensor("");
    setReadingValue("");
    setRecordedAt("");

    setAdditionalField(initialAdditionalField);
    setAdditionalSensor(initialAdditionalSensor);
    setShowAddField(false);
    setShowAddSensorFor(null);

    setEditingAreaFor(null);
    setEditedArea("");
    setSelectedGrowthStages({});
    setHistoryForField(null);
    setGrowthHistory([]);

    setLoginEmail("");
    setLoginPassword("");

    setMessage("");
    setError("");
  }

  // GET ALL REGISTERED SENSORS
  const allSensors = fields.flatMap((field) =>
    (field.sensors || []).map((sensor) => ({
      ...sensor,
      fieldName: field.name,
      farmName: field.farm_name,
    }))
  );

  // GET SELECTED SENSOR DETAILS
  const selectedSensorInfo = allSensors.find(
    (sensor) => sensor.sensor_id === selectedSensor
  );

  const selectedSensorType: SensorType =
    selectedSensorInfo?.sensor_type || "soil_moisture";

  const selectedSensorDetails = SENSOR_DETAILS[selectedSensorType];

  // ADD A FIELD TO THE EXISTING FARM
  async function handleAddField(
    e: React.FormEvent<HTMLFormElement>
  ) {
    e.preventDefault();

    if (fields.length === 0) {
      showError("No registered farm was found.");
      return;
    }

    const farmId = fields[0].farm_id;

    if (!farmId) {
      showError(
        "Farm ID is missing. Please check the backend FieldListItem response."
      );
      return;
    }

    if (!additionalField.fieldName.trim()) {
      showError("Please enter a field name.");
      return;
    }

    const areaValue = Number(additionalField.area);

    if (
      !additionalField.area.trim() ||
      !Number.isFinite(areaValue) ||
      areaValue <= 0
    ) {
      showError("Please enter a valid field area.");
      return;
    }

    const coordinates = validateCoordinates(
      additionalField.latitude,
      additionalField.longitude
    );

    if (!coordinates.valid) {
      return;
    }

    setLoading(true);
    setError("");
    setMessage("");

    try {
      await addField(farmId, {
        field_name: additionalField.fieldName.trim(),
        field_location: additionalField.fieldLocation.trim(),
        field_area: areaValue,
        crop_type: additionalField.crop,
        growth_stage: additionalField.growthStage,
        soil_type: additionalField.soil,
        latitude: coordinates.latitude,
        longitude: coordinates.longitude,
      });

      await loadData();

      setAdditionalField(initialAdditionalField);
      setShowAddField(false);

      showMessage("New field added successfully!");
    } catch (err) {
      showError(
        err instanceof Error
          ? err.message
          : "Unable to add the new field."
      );
    } finally {
      setLoading(false);
    }
  }

  // ADD A SENSOR TO A SELECTED FIELD
  async function handleAddSensor(
    e: React.FormEvent<HTMLFormElement>,
    fieldId: number
  ) {
    e.preventDefault();

    if (!additionalSensor.sensorId.trim()) {
      showError("Please enter a sensor ID.");
      return;
    }

    setLoading(true);
    setError("");
    setMessage("");

    try {
      await addSensor(fieldId, {
        sensor_id: additionalSensor.sensorId.trim(),
        sensor_type: additionalSensor.sensorType,
      });

      await loadData();

      setAdditionalSensor(initialAdditionalSensor);
      setShowAddSensorFor(null);

      showMessage("New sensor added successfully!");
    } catch (err) {
      showError(
        err instanceof Error
          ? err.message
          : "Unable to add the sensor."
      );
    } finally {
      setLoading(false);
    }
  }

  // UPDATE FIELD AREA
  async function handleUpdateArea(
    e: React.FormEvent<HTMLFormElement>,
    fieldId: number
  ) {
    e.preventDefault();

    const areaValue = Number(editedArea);

    if (
      editedArea.trim() === "" ||
      !Number.isFinite(areaValue) ||
      areaValue <= 0
    ) {
      showError("Please enter a valid area greater than zero.");
      return;
    }

    setLoading(true);
    setError("");
    setMessage("");

    try {
      await updateFieldArea(fieldId, areaValue);

      await loadData();

      setEditingAreaFor(null);
      setEditedArea("");

      showMessage("Field area updated successfully!");
    } catch (err) {
      showError(
        err instanceof Error
          ? err.message
          : "Unable to update field area."
      );
    } finally {
      setLoading(false);
    }
  }

  // UPDATE CROP GROWTH STAGE
  async function handleUpdateGrowthStage(fieldId: number) {
    const newStage = selectedGrowthStages[fieldId];

    if (!newStage) {
      showError("Please select a growth stage first.");
      return;
    }

    setLoading(true);
    setError("");
    setMessage("");

    try {
      await updateGrowthStage(fieldId, newStage);

      await loadData();

      setSelectedGrowthStages((previous) => {
        const updated = { ...previous };
        delete updated[fieldId];
        return updated;
      });

      showMessage("Crop growth stage updated successfully!");
    } catch (err) {
      showError(
        err instanceof Error
          ? err.message
          : "Unable to update growth stage."
      );
    } finally {
      setLoading(false);
    }
  }

  // VIEW GROWTH-STAGE HISTORY
  async function handleViewGrowthHistory(fieldId: number) {
    if (historyForField === fieldId) {
      setHistoryForField(null);
      setGrowthHistory([]);
      return;
    }

    setLoading(true);
    setError("");

    try {
      const history = await getGrowthStageHistory(fieldId);

      setGrowthHistory(history);
      setHistoryForField(fieldId);
    } catch (err) {
      showError(
        err instanceof Error
          ? err.message
          : "Unable to load growth-stage history."
      );
    } finally {
      setLoading(false);
    }
  }

  // SAVE SENSOR READING
  async function submitReading(
    e: React.FormEvent<HTMLFormElement>
  ) {
    e.preventDefault();

    if (!selectedSensor) {
      showError("Please select a registered sensor.");
      return;
    }

    if (!recordedAt) {
      showError("Please select the reading date and time.");
      return;
    }

    const numericValue = Number(readingValue);

    if (
      readingValue.trim() === "" ||
      !Number.isFinite(numericValue) ||
      numericValue < selectedSensorDetails.min ||
      numericValue > selectedSensorDetails.max
    ) {
      showError(
        `${selectedSensorDetails.label} must be between ${selectedSensorDetails.min} and ${selectedSensorDetails.max} ${selectedSensorDetails.unit}.`
      );
      return;
    }

    setLoading(true);
    setMessage("");
    setError("");

    try {
      await saveReading({
        sensor_id: selectedSensor,
        value: numericValue,
        recorded_at: new Date(recordedAt).toISOString(),
      });

      await loadData();

      setReadingValue("");
      setRecordedAt("");

      showMessage("Sensor reading saved successfully!");
    } catch (err) {
      showError(
        err instanceof Error
          ? err.message
          : "Unable to save sensor reading."
      );
    } finally {
      setLoading(false);
    }
  }

  // DISPLAY DATE AND TIME IN A SHORT FORMAT
  function formatForecastDate(dateTime: string) {
    const date = new Date(dateTime);

    if (Number.isNaN(date.getTime())) {
      return dateTime;
    }

    return date.toLocaleString([], {
      weekday: "short",
      hour: "numeric",
      minute: "2-digit",
    });
  }

  return (
    <main>
      {/* WELCOME PAGE */}
      {screen === "welcome" && (
        <div className="welcome-page">
          <nav className="navbar">
            <div className="brand">कृषिधारा</div>

            <div className="nav-actions">
              <select
                value={language}
                onChange={(e) => changeLanguage(e.target.value)}
                className="language-select"
                aria-label="Select language"
              >
                <option value="English">English</option>
                <option value="Hindi">हिन्दी</option>
                <option value="Kannada">ಕನ್ನಡ</option>
              </select>

              <button
                className="nav-login"
                onClick={() => setScreen("login")}
              >
                {t.login}
              </button>
            </div>
          </nav>

          <section className="hero">
            <div className="hero-content">
              <span className="eyebrow">{t.heroEyebrow}</span>

              <h1>{t.welcome}</h1>

              <p>{t.description}</p>

              <div className="hero-buttons">
                <button
                  className="primary-button"
                  onClick={() => setScreen("register")}
                >
                  {t.start} <span>→</span>
                </button>

                <button
                  className="secondary-button"
                  onClick={() => setScreen("login")}
                >
                  {t.haveAccount}
                </button>
              </div>

              <div className="hero-points">
                <span>{t.pointSoil}</span>
                <span>{t.pointWeather}</span>
                <span>{t.pointIrrigation}</span>
              </div>
            </div>

            <div className="hero-collage">
              <div className="collage-main">
                <img
                  src="https://images.unsplash.com/photo-1500382017468-9049fed747ef?w=1000"
                  alt="Green agricultural fields"
                />
              </div>

              <div className="collage-small collage-top">
                <img
                  src="https://images.unsplash.com/photo-1523348837708-15d4a09cfac2?w=700"
                  alt="Agricultural crops"
                />
              </div>

              <div className="collage-small collage-bottom">
                <img
                  src="https://images.unsplash.com/photo-1464226184884-fa280b87c399?w=700"
                  alt="Fresh farm produce"
                />
              </div>

              <div className="collage-label">
                <strong>{t.artTitle}</strong>
                <span>{t.artSub}</span>
              </div>
            </div>
          </section>

          <section className="features-section">
            <div className="section-heading">
              <span className="eyebrow">{t.featuresEyebrow}</span>
              <h2>{t.features}</h2>
              <p>{t.featuresSub}</p>
            </div>

            <div className="feature-grid">
              <div className="feature-card">
                <div className="feature-symbol">01</div>
                <h3>{t.f1t}</h3>
                <p>{t.f1d}</p>
              </div>

              <div className="feature-card">
                <div className="feature-symbol">02</div>
                <h3>{t.f2t}</h3>
                <p>{t.f2d}</p>
              </div>

              <div className="feature-card">
                <div className="feature-symbol">03</div>
                <h3>{t.f3t}</h3>
                <p>{t.f3d}</p>
              </div>
            </div>
          </section>

          <footer className="footer">
            <strong>कृषिधारा</strong>
            <span>{t.footer}</span>
          </footer>
        </div>
      )}

      {/* CREATE ACCOUNT */}
      {screen === "register" && (
        <div className="form-page">
          <div className="form-brand">कृषिधारा</div>

          <div className="form-card">
            <span className="eyebrow">CREATE YOUR ACCOUNT</span>
            <h1>Welcome to KrishiDhara</h1>
            <p>First, let's get to know you.</p>

            <form onSubmit={registerFarmer}>
              <label>Full name</label>
              <input
                required
                placeholder="Enter your name"
                value={farmer.name}
                onChange={(e) =>
                  setFarmer({ ...farmer, name: e.target.value })
                }
              />

              <label>Email address</label>
              <input
                required
                type="email"
                placeholder="Enter your email"
                value={farmer.email}
                onChange={(e) =>
                  setFarmer({ ...farmer, email: e.target.value })
                }
              />

              <label>Phone number</label>
              <input
                required
                type="tel"
                placeholder="Enter your phone number"
                value={farmer.phone}
                onChange={(e) =>
                  setFarmer({ ...farmer, phone: e.target.value })
                }
              />

              <label>Password</label>
              <input
                required
                minLength={8}
                type="password"
                placeholder="At least 8 characters"
                value={farmer.password}
                onChange={(e) =>
                  setFarmer({ ...farmer, password: e.target.value })
                }
              />

              {error && <p className="error-message">{error}</p>}
              {message && <p className="success-message">{message}</p>}

              <button
                className="primary-button full-button"
                type="submit"
                disabled={loading}
              >
                {loading
                  ? "Creating account..."
                  : "Continue to farm details →"}
              </button>
            </form>

            <button
              className="text-button"
              onClick={() => {
                setError("");
                setMessage("");
                setScreen("welcome");
              }}
            >
              ← Back to home
            </button>
          </div>
        </div>
      )}

      {/* INITIAL FARM REGISTRATION */}
      {screen === "farm" && (
        <div className="form-page">
          <div className="form-brand">कृषिधारा</div>

          <div className="form-card">
            <span className="eyebrow">FARM REGISTRATION</span>
            <h1>Tell us about your farm</h1>
            <p>
              These details help us organise your farm monitoring.
            </p>

            <form onSubmit={registerFarm}>
              <label>Farm name</label>
              <input
                required
                placeholder="Example: Green Valley Farm"
                value={farm.name}
                onChange={(e) =>
                  setFarm({ ...farm, name: e.target.value })
                }
              />

              <label>Farm location</label>
              <input
                required
                placeholder="Village, district, state, country"
                value={farm.location}
                onChange={(e) =>
                  setFarm({ ...farm, location: e.target.value })
                }
              />

              <label>Field name</label>
              <input
                required
                placeholder="Example: Field A"
                value={farm.fieldName}
                onChange={(e) =>
                  setFarm({ ...farm, fieldName: e.target.value })
                }
              />

              <label>Field location</label>
              <input
                required
                placeholder="Example: North Side"
                value={farm.fieldLocation}
                onChange={(e) =>
                  setFarm({ ...farm, fieldLocation: e.target.value })
                }
              />

              {/* FIELD GPS COORDINATES */}
              <div
                style={{
                  marginTop: "18px",
                  marginBottom: "10px",
                  padding: "15px",
                  background: "var(--tint)",
                  border: "1px solid #e1ebe2",
                  borderRadius: "12px",
                }}
              >
                <strong style={{ color: "var(--ink)" }}>
                  📍 Field GPS Coordinates (Optional)
                </strong>

                <p
                  style={{
                    fontSize: "12px",
                    color: "var(--ink-muted)",
                    margin: "6px 0 12px",
                  }}
                >
                  Enter the GPS location of this specific field.
                  Leave both empty if coordinates are not available.
                </p>

                <label>Latitude</label>
                <input
                  type="number"
                  step="any"
                  min="-90"
                  max="90"
                  placeholder="Example: 12.899824"
                  value={farm.latitude}
                  onChange={(e) =>
                    setFarm({ ...farm, latitude: e.target.value })
                  }
                />

                <label>Longitude</label>
                <input
                  type="number"
                  step="any"
                  min="-180"
                  max="180"
                  placeholder="Example: 74.877380"
                  value={farm.longitude}
                  onChange={(e) =>
                    setFarm({ ...farm, longitude: e.target.value })
                  }
                />
              </div>

              <label>Field area (acres)</label>
              <input
                required
                type="number"
                min="0.01"
                step="0.01"
                placeholder="Example: 2.5"
                value={farm.area}
                onChange={(e) =>
                  setFarm({ ...farm, area: e.target.value })
                }
              />

              <label>Crop type</label>
              <select
                required
                value={farm.crop}
                onChange={(e) =>
                  setFarm({ ...farm, crop: e.target.value })
                }
              >
                <option value="">Select crop</option>
                {CROP_OPTIONS.map((crop) => (
                  <option key={crop} value={crop}>
                    {crop}
                  </option>
                ))}
              </select>

              <label>Crop growth stage</label>
              <select
                required
                value={farm.growthStage}
                onChange={(e) =>
                  setFarm({
                    ...farm,
                    growthStage: e.target.value,
                  })
                }
              >
                <option value="">Select growth stage</option>
                {GROWTH_STAGES.map((stage) => (
                  <option key={stage}>{stage}</option>
                ))}
              </select>

              <label>Soil type</label>
              <select
                required
                value={farm.soil}
                onChange={(e) =>
                  setFarm({ ...farm, soil: e.target.value })
                }
              >
                <option value="">Select soil type</option>
                <option>Clay</option>
                <option>Sandy</option>
                <option>Loamy</option>
                <option>Black Soil</option>
                <option>Red Soil</option>
                <option>Other</option>
              </select>

              <label>Sensor ID</label>
              <input
                required
                placeholder="Example: SENSOR001"
                value={farm.sensorId}
                onChange={(e) =>
                  setFarm({
                    ...farm,
                    sensorId: e.target.value,
                  })
                }
              />

              <label>Sensor type</label>
              <select
                required
                value={farm.sensorType}
                onChange={(e) =>
                  setFarm({
                    ...farm,
                    sensorType: e.target.value as SensorType,
                  })
                }
              >
                <option value="soil_moisture">Soil moisture (%)</option>
                <option value="air_temperature">Air temperature (°C)</option>
                <option value="air_humidity">Air humidity (%)</option>
                <option value="soil_temperature">Soil temperature (°C)</option>
                <option value="rainfall">Rainfall (mm)</option>
                <option value="soil_ph">Soil pH</option>
              </select>

              {error && <p className="error-message">{error}</p>}
              {message && <p className="success-message">{message}</p>}

              <button
                className="primary-button full-button"
                type="submit"
                disabled={loading}
              >
                {loading ? "Registering..." : "Complete registration →"}
              </button>
            </form>
          </div>
        </div>
      )}

      {/* LOGIN */}
      {screen === "login" && (
        <div className="form-page auth-page">
          <div className="auth-form-col">
            <div className="auth-top">
              <div className="form-brand">
                <BrandMark />
                कृषिधारा
              </div>
              <LanguageSelector language={language} setLanguage={changeLanguage} />

            </div>

            <div className="form-card">
              <span className="eyebrow">{t.loginEyebrow}</span>
              <h1>{t.loginTitle}</h1>
              <p>{t.loginSub}</p>

              <form onSubmit={login}>
                <label>{t.emailLabel}</label>
                <input
                  required
                  type="email"
                  placeholder={t.emailPh}
                  value={loginEmail}
                  onChange={(e) => setLoginEmail(e.target.value)}
                />

                <label>{t.passwordLabel}</label>
                <div className="password-field">
                  <input
                    required
                    type={showLoginPassword ? "text" : "password"}
                    placeholder={t.passwordPh}
                    value={loginPassword}
                    onChange={(e) => setLoginPassword(e.target.value)}
                    onKeyUp={(e) => setCapsOn(e.getModifierState("CapsLock"))}
                    onBlur={() => setCapsOn(false)}
                  />
                  <button
                    type="button"
                    className="password-toggle"
                    onClick={() => setShowLoginPassword(!showLoginPassword)}
                    aria-pressed={showLoginPassword}
                  >
                    {showLoginPassword ? t.hidePassword : t.showPassword}
                  </button>
                </div>
                {capsOn && <p className="caps-hint">{t.capsOn}</p>}

                {error && <p className="error-message">{error}</p>}

                <button className="primary-button full-button" type="submit" disabled={loading}>
                  {loading && <span className="button-spinner" aria-hidden="true" />}
                  {loading ? t.loggingIn : t.loginBtn}
                </button>
              </form>

              <button
                className="text-button"
                onClick={() => {
                  setError("");
                  setMessage("");
                  setScreen("register");
                }}
              >
                {t.newFarmer}
              </button>

              <button
                className="text-button"
                onClick={() => {
                  setError("");
                  setMessage("");
                  setScreen("welcome");
                }}
              >
                {t.backHome}
              </button>
            </div>
          </div>

          <div className="auth-art">
            <InteractiveField t={t} />
          </div>
        </div>
      )}

      {/* DASHBOARD */}
      {screen === "dashboard" && (
        <div className="dashboard-page">
          <nav className="dashboard-nav">
            <div className="brand">
              <BrandMark />
              कृषिधारा
            </div>

            <div className="dashboard-nav-right">
              <LanguageSelector language={language} setLanguage={changeLanguage} />
              <AlertControls fields={fields} language={language} t={t} onViewAll={() => setTab("alerts")} />
              <ViewToggle />

              <span className="nav-welcome">
                {t.hello}, {farmer.name || "Farmer"}
              </span>

              <button className="logout-button" onClick={logout}>
                {t.logout}
              </button>
            </div>
          </nav>

          <div className="dashboard-container">
{tab === "home" && (
<>
            <header className="dashboard-heading dashboard-hero">
              <FieldPatchwork
                className="dashboard-hero-art"
                width={1200}
                height={240}
                depth={6}
                seed={fields[0]?.id ? fields[0].id * 7 + 3 : 5}
                crop={fields[0]?.crop_type}
              />
              <div className="dashboard-hero-text">
                <span className="eyebrow">{t.dashEyebrow}</span>
                <h1>{t.dashTitle}</h1>
                <p>{t.dashSub}</p>
              </div>
            </header>
</>
)}

            {error && <p className="error-message">{error}</p>}
            {message && <p className="success-message">{message}</p>}

{tab === "home" && (
<>
            {/* FARM WEATHER */}
            <WeatherPanel
              weather={weather}
              loading={weatherLoading}
              error={weatherError}
              updatedAt={weatherUpdatedAt}
              onRefresh={loadData}
              t={t}
              language={language}
              formatDate={formatForecastDate}
            />

            {/* REGISTERED FARM DETAILS */}
            <section className="farm-details-card">
              <div>
                <span className="eyebrow">REGISTERED FARM</span>

                <h2>
                  {fields[0]?.farm_name ||
                    farm.name ||
                    "No farm registered"}
                </h2>

                <p>
                  {fields[0]?.farm_location ||
                    farm.location ||
                    "Location not provided"}
                </p>
              </div>

              <div className="farm-detail-grid">
                <div>
                  <span>Total field area</span>
                  <strong>
                    {fields.length > 0
                      ? `${fields.reduce(
                          (total, field) =>
                            total + (Number(field.area) || 0),
                          0
                        ).toFixed(2)} acres`
                      : "—"}
                  </strong>
                </div>

                <div>
                  <span>Registered fields</span>
                  <strong>{fields.length}</strong>
                </div>

                <div>
                  <span>Registered sensors</span>
                  <strong>{allSensors.length}</strong>
                </div>

                <div>
                  <span>Farmer</span>
                  <strong>{farmer.name || "—"}</strong>
                </div>
              </div>
            </section>

</>
)}
{tab === "fields" && (
<>
            {/* ADD FIELD */}
            <section className="farm-details-card">
              <div>
                <span className="eyebrow">FARM MANAGEMENT</span>
                <h2>Manage your fields</h2>
                <p>
                  Add another field to your existing registered farm.
                  You do not need to register another farm.
                </p>
              </div>

              <button
                type="button"
                className="primary-button"
                onClick={() => {
                  setShowAddField(!showAddField);
                  setShowAddSensorFor(null);
                  setAdditionalField(initialAdditionalField);
                  setError("");
                  setMessage("");
                }}
                disabled={fields.length === 0}
              >
                {showAddField ? "Cancel" : "+ Add another field"}
              </button>

              {showAddField && (
                <form
                  onSubmit={handleAddField}
                  style={{ marginTop: "20px" }}
                >
                  <label>Field name</label>
                  <input
                    required
                    placeholder="Example: Field B"
                    value={additionalField.fieldName}
                    onChange={(e) =>
                      setAdditionalField({
                        ...additionalField,
                        fieldName: e.target.value,
                      })
                    }
                  />

                  <label>Field location</label>
                  <input
                    required
                    placeholder="Example: South Side"
                    value={additionalField.fieldLocation}
                    onChange={(e) =>
                      setAdditionalField({
                        ...additionalField,
                        fieldLocation: e.target.value,
                      })
                    }
                  />

                  {/* ADDITIONAL FIELD GPS COORDINATES */}
                  <div
                    style={{
                      marginTop: "18px",
                      marginBottom: "10px",
                      padding: "15px",
                      background: "var(--tint)",
                      border: "1px solid #e1ebe2",
                      borderRadius: "12px",
                    }}
                  >
                    <strong style={{ color: "var(--ink)" }}>
                      📍 Field GPS Coordinates (Optional)
                    </strong>

                    <p
                      style={{
                        fontSize: "12px",
                        color: "var(--ink-muted)",
                        margin: "6px 0 12px",
                      }}
                    >
                      Enter the GPS location of this specific field.
                      Leave both empty if coordinates are not available.
                    </p>

                    <label>Latitude</label>
                    <input
                      type="number"
                      step="any"
                      min="-90"
                      max="90"
                      placeholder="Example: 12.899824"
                      value={additionalField.latitude}
                      onChange={(e) =>
                        setAdditionalField({
                          ...additionalField,
                          latitude: e.target.value,
                        })
                      }
                    />

                    <label>Longitude</label>
                    <input
                      type="number"
                      step="any"
                      min="-180"
                      max="180"
                      placeholder="Example: 74.877380"
                      value={additionalField.longitude}
                      onChange={(e) =>
                        setAdditionalField({
                          ...additionalField,
                          longitude: e.target.value,
                        })
                      }
                    />
                  </div>

                  <label>Field area (acres)</label>
                  <input
                    required
                    type="number"
                    min="0.01"
                    step="0.01"
                    placeholder="Example: 1.5"
                    value={additionalField.area}
                    onChange={(e) =>
                      setAdditionalField({
                        ...additionalField,
                        area: e.target.value,
                      })
                    }
                  />

                  <label>Crop type</label>
                  <select
                    required
                    value={additionalField.crop}
                    onChange={(e) =>
                      setAdditionalField({
                        ...additionalField,
                        crop: e.target.value,
                      })
                    }
                  >
                    <option value="">Select crop</option>
                    {CROP_OPTIONS.map((crop) => (
                      <option key={crop} value={crop}>
                        {crop}
                      </option>
                    ))}
                  </select>

                  <label>Crop growth stage</label>
                  <select
                    required
                    value={additionalField.growthStage}
                    onChange={(e) =>
                      setAdditionalField({
                        ...additionalField,
                        growthStage: e.target.value,
                      })
                    }
                  >
                    <option value="">Select growth stage</option>
                    {GROWTH_STAGES.map((stage) => (
                      <option key={stage}>{stage}</option>
                    ))}
                  </select>

                  <label>Soil type</label>
                  <select
                    required
                    value={additionalField.soil}
                    onChange={(e) =>
                      setAdditionalField({
                        ...additionalField,
                        soil: e.target.value,
                      })
                    }
                  >
                    <option value="">Select soil type</option>
                    <option>Clay</option>
                    <option>Sandy</option>
                    <option>Loamy</option>
                    <option>Black Soil</option>
                    <option>Red Soil</option>
                    <option>Other</option>
                  </select>

                  <button
                    type="submit"
                    className="primary-button full-button"
                    disabled={loading}
                  >
                    {loading ? "Adding field..." : "Save new field"}
                  </button>
                </form>
              )}
            </section>

</>
)}
{tab === "advice" && (
<>
            {/* AI IRRIGATION ADVISOR */}
            <IrrigationAdvicePanel fields={fields} weather={weather} language={language} t={t} />

</>
)}
{tab === "alerts" && (
<>
            <AlertsPanel fields={fields} language={language} t={t} />

</>
)}
<BottomNav tab={tab} setTab={setTab} t={t} />
            {/* ASK KRISHIDHARA (floating chatbot, bottom-right) */}
            <ChatBot language={language} t={t} />

{tab === "fields" && (
<>
            {/* FIELD AND SENSOR MANAGEMENT */}
            <section className="sensor-section">
              <div className="section-heading left-heading">
                <span className="eyebrow">FIELD MONITORING</span>
                <h2>{t.registeredFields}</h2>
                <p>
                  View each field and manage its sensors separately.
                </p>
              </div>

              {fields.length === 0 ? (
                <p>No registered fields found yet.</p>
              ) : (
                <div className="sensor-grid">
                  {fields.map((field) => (
                    <div
                      className="sensor-card"
                      key={field.id}
                      data-crop={field.crop_type || "Other"}
                    >
                      <span>
                        {field.location || "Field location not provided"}
                      </span>

                      <h3>{field.name}</h3>

                      <p>
                        {t.cropLabel}: {field.crop_type || "—"}
                      </p>

                      {(() => {
                        const latest = readings.find(
                          (reading) =>
                            reading.field_id === field.id &&
                            reading.sensor_type === "soil_moisture"
                        );

                        return latest ? (
                          <div className="field-gauge">
                            <div className="field-gauge-head">
                              <span>{t.soilNow}</span>
                              <strong>{latest.value}%</strong>
                            </div>
                            <SoilGauge
                              value={latest.value}
                              labels={{ dry: t.dry, good: t.good, wet: t.wet }}
                            />
                          </div>
                        ) : (
                          <p className="field-gauge-empty">{t.gaugeNone}</p>
                        );
                      })()}

                      {/* FIELD AREA EDIT */}
                      <div style={{ marginTop: "14px" }}>
                        <div
                          style={{
                            display: "flex",
                            alignItems: "center",
                            gap: "10px",
                          }}
                        >
                          <p style={{ margin: 0 }}>
                            {t.areaLabel}: {Number(field.area).toFixed(2)} {t.acres}
                          </p>

                          {editingAreaFor !== field.id && (
                            <button
                              type="button"
                              aria-label={`Edit area of ${field.name}`}
                              title="Edit field area"
                              onClick={() => {
                                setEditingAreaFor(field.id);
                                setEditedArea(String(field.area));
                                setError("");
                                setMessage("");
                              }}
                              style={{
                                width: "32px",
                                height: "32px",
                                display: "inline-flex",
                                alignItems: "center",
                                justifyContent: "center",
                                borderRadius: "50%",
                                border: "1px solid #dce9df",
                                background: "var(--tint)",
                                color: "var(--accent-text)",
                                cursor: "pointer",
                                padding: 0,
                                flexShrink: 0,
                              }}
                            >
                              <svg
                                width="15"
                                height="15"
                                viewBox="0 0 24 24"
                                fill="none"
                                stroke="currentColor"
                                strokeWidth="1.8"
                                strokeLinecap="round"
                                strokeLinejoin="round"
                                aria-hidden="true"
                              >
                                <path d="M12 20h9" />
                                <path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L8 18l-4 1 1-4Z" />
                              </svg>
                            </button>
                          )}
                        </div>

                        {editingAreaFor === field.id && (
                          <form
                            onSubmit={(e) =>
                              handleUpdateArea(e, field.id)
                            }
                            style={{
                              marginTop: "12px",
                              padding: "14px",
                              background: "var(--tint)",
                              border: "1px solid #e1ebe2",
                              borderRadius: "12px",
                            }}
                          >
                            <label
                              style={{
                                display: "block",
                                fontSize: "13px",
                                marginBottom: "7px",
                              }}
                            >
                              New field area (acres)
                            </label>

                            <input
                              required
                              type="number"
                              min="0.01"
                              step="0.01"
                              value={editedArea}
                              onChange={(e) =>
                                setEditedArea(e.target.value)
                              }
                              placeholder="Enter new area"
                            />

                            <div
                              style={{
                                display: "flex",
                                gap: "8px",
                                marginTop: "10px",
                              }}
                            >
                              <button
                                type="submit"
                                className="primary-button"
                                disabled={loading}
                              >
                                {loading ? "Saving..." : "Save"}
                              </button>

                              <button
                                type="button"
                                className="text-button"
                                disabled={loading}
                                onClick={() => {
                                  setEditingAreaFor(null);
                                  setEditedArea("");
                                }}
                              >
                                Cancel
                              </button>
                            </div>
                          </form>
                        )}
                      </div>

                      <p style={{ marginTop: "14px" }}>
                        {t.soilLabel}: {field.soil_type || "—"}
                      </p>

                      {/* FIELD GPS COORDINATES */}
                      <div
                        style={{
                          marginTop: "14px",
                          padding: "14px",
                          background: "var(--tint)",
                          border: "1px solid #e1ebe2",
                          borderRadius: "12px",
                        }}
                      >
                        <strong
                          style={{
                            display: "block",
                            color: "var(--ink)",
                            fontSize: "13px",
                            marginBottom: "8px",
                          }}
                        >
                          📍 Field GPS Coordinates
                        </strong>

                        {field.latitude != null &&
                        field.longitude != null ? (
                          <>
                            <p
                              style={{
                                margin: "5px 0",
                                fontSize: "13px",
                                color: "var(--ink-soft)",
                              }}
                            >
                              Latitude: {Number(field.latitude).toFixed(6)}°
                            </p>

                            <p
                              style={{
                                margin: "5px 0",
                                fontSize: "13px",
                                color: "var(--ink-soft)",
                              }}
                            >
                              Longitude: {Number(field.longitude).toFixed(6)}°
                            </p>
                          </>
                        ) : (
                          <p
                            style={{
                              margin: 0,
                              fontSize: "12px",
                              color: "var(--ink-muted)",
                            }}
                          >
                            GPS coordinates have not been added for this field.
                          </p>
                        )}
                      </div>

                      {/* CROP DEVELOPMENT AND GROWTH-STAGE HISTORY */}
                      <div
                        style={{
                          marginTop: "24px",
                          padding: "18px",
                          background: "var(--tint)",
                          border: "1px solid #e1ebe2",
                          borderRadius: "14px",
                        }}
                      >
                        <div
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            gap: "10px",
                            marginBottom: "18px",
                          }}
                        >
                          <span
                            style={{
                              fontSize: "13px",
                              color: "var(--ink-muted)",
                              fontWeight: 600,
                              letterSpacing: "0.5px",
                            }}
                          >
                            CROP DEVELOPMENT
                          </span>

                          <span
                            style={{
                              fontSize: "13px",
                              color: "var(--accent-text)",
                              background: "var(--chip)",
                              padding: "6px 12px",
                              borderRadius: "20px",
                              fontWeight: 600,
                              whiteSpace: "nowrap",
                            }}
                          >
                            {field.growth_stage || "Not set"}
                          </span>
                        </div>

                        <label
                          style={{
                            display: "block",
                            fontSize: "13px",
                            color: "var(--ink-muted)",
                            marginBottom: "8px",
                          }}
                        >
                          Update growth stage
                        </label>

                        <select
                          value={selectedGrowthStages[field.id] || ""}
                          onChange={(e) =>
                            setSelectedGrowthStages((previous) => ({
                              ...previous,
                              [field.id]: e.target.value as GrowthStage,
                            }))
                          }
                          style={{
                            width: "100%",
                            padding: "12px",
                            border: "1px solid #d8e4da",
                            borderRadius: "10px",
                            background: "#ffffff",
                            fontSize: "14px",
                            marginBottom: "10px",
                          }}
                        >
                          <option value="">Choose a new stage</option>

                          {GROWTH_STAGES.map((stage) => (
                            <option key={stage} value={stage}>
                              {stage}
                            </option>
                          ))}
                        </select>

                        <button
                          type="button"
                          className="primary-button"
                          style={{ width: "100%" }}
                          disabled={
                            loading ||
                            !selectedGrowthStages[field.id] ||
                            selectedGrowthStages[field.id] ===
                              field.growth_stage
                          }
                          onClick={() =>
                            handleUpdateGrowthStage(field.id)
                          }
                        >
                          {loading
                            ? "Updating..."
                            : "Update growth stage"}
                        </button>

                        {/* HISTORY TOGGLE */}
                        <button
                          type="button"
                          onClick={() =>
                            handleViewGrowthHistory(field.id)
                          }
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            width: "100%",
                            marginTop: "18px",
                            padding: 0,
                            border: "none",
                            background: "transparent",
                            color: "var(--accent-text)",
                            fontSize: "13px",
                            fontWeight: 600,
                            cursor: "pointer",
                          }}
                        >
                          <span>
                            {historyForField === field.id
                              ? "Hide stage history"
                              : "View stage history"}
                          </span>

                          <span>
                            {historyForField === field.id ? "−" : "+"}
                          </span>
                        </button>

                        {/* GROWTH-STAGE HISTORY TIMELINE */}
                        {historyForField === field.id && (
                          <div
                            style={{
                              marginTop: "16px",
                              padding: "16px",
                              background: "#ffffff",
                              border: "1px solid #e1ebe2",
                              borderRadius: "12px",
                            }}
                          >
                            <div
                              style={{
                                display: "flex",
                                justifyContent: "space-between",
                                alignItems: "center",
                                marginBottom: "14px",
                              }}
                            >
                              <span
                                style={{
                                  fontSize: "14px",
                                  fontWeight: 600,
                                  color: "var(--ink)",
                                }}
                              >
                                Stage history
                              </span>

                              <span
                                style={{
                                  fontSize: "11px",
                                  color: "var(--ink-muted)",
                                }}
                              >
                                {growthHistory.length} updates
                              </span>
                            </div>

                            {growthHistory.length === 0 ? (
                              <p
                                style={{
                                  fontSize: "13px",
                                  color: "var(--ink-muted)",
                                }}
                              >
                                No stage changes recorded yet.
                              </p>
                            ) : (
                              <div>
                                {[...growthHistory]
                                  .reverse()
                                  .map((item) => (
                                    <div
                                      key={item.id}
                                      style={{
                                        display: "flex",
                                        gap: "12px",
                                        padding: "12px 0",
                                        borderTop: "1px solid #edf1ed",
                                      }}
                                    >
                                      <div
                                        style={{
                                          width: "9px",
                                          height: "9px",
                                          minWidth: "9px",
                                          borderRadius: "50%",
                                          background: "var(--cane)",
                                          marginTop: "5px",
                                        }}
                                      />

                                      <div>
                                        <p
                                          style={{
                                            margin: 0,
                                            fontSize: "13px",
                                            color: "var(--ink)",
                                            lineHeight: 1.6,
                                          }}
                                        >
                                          {item.previous_stage} →{" "}
                                          {item.new_stage}
                                        </p>

                                        <p
                                          style={{
                                            margin: "4px 0 0",
                                            fontSize: "11px",
                                            color: "var(--ink-muted)",
                                          }}
                                        >
                                          {new Date(
                                            item.changed_at
                                          ).toLocaleString()}
                                        </p>
                                      </div>
                                    </div>
                                  ))}
                              </div>
                            )}
                          </div>
                        )}
                      </div>

                      {/* SENSOR DETAILS */}
                      <div style={{ marginTop: "24px" }}>
                        <div
                          style={{
                            display: "flex",
                            alignItems: "center",
                            gap: "10px",
                            marginBottom: "12px",
                          }}
                        >
                          <strong>Sensors</strong>

                          <span
                            style={{
                              fontSize: "12px",
                              fontWeight: 600,
                              color: "var(--accent-text)",
                              background: "var(--chip)",
                              padding: "4px 9px",
                              borderRadius: "20px",
                            }}
                          >
                            {field.sensors?.length || 0}
                          </span>
                        </div>

                        {field.sensors && field.sensors.length > 0 ? (
                          field.sensors.map((sensor) => (
                            <div
                              key={sensor.id}
                              style={{
                                display: "flex",
                                justifyContent: "space-between",
                                alignItems: "center",
                                gap: "8px",
                                padding: "7px 0",
                                fontSize: "13px",
                              }}
                            >
                              <span
                                style={{
                                  display: "flex",
                                  alignItems: "center",
                                  gap: "8px",
                                }}
                              >
                                <span
                                  style={{
                                    width: "7px",
                                    height: "7px",
                                    borderRadius: "50%",
                                    background: "var(--cane)",
                                  }}
                                />

                                {sensor.sensor_id}
                              </span>

                              <span
                                style={{
                                  color: "var(--ink-muted)",
                                  fontSize: "12px",
                                  textAlign: "right",
                                }}
                              >
                                {
                                  SENSOR_DETAILS[
                                    sensor.sensor_type || "soil_moisture"
                                  ].label
                                }
                              </span>
                            </div>
                          ))
                        ) : (
                          <p>No sensors added to this field.</p>
                        )}
                      </div>

                      {/* ADD SENSOR */}
                      <button
                        type="button"
                        className="primary-button"
                        style={{
                          width: "100%",
                          marginTop: "14px",
                        }}
                        onClick={() => {
                          setShowAddSensorFor(
                            showAddSensorFor === field.id
                              ? null
                              : field.id
                          );
                          setShowAddField(false);
                          setAdditionalSensor(initialAdditionalSensor);
                          setError("");
                          setMessage("");
                        }}
                      >
                        {showAddSensorFor === field.id
                          ? "Cancel"
                          : "+ Add sensor"}
                      </button>

                      {showAddSensorFor === field.id && (
                        <form
                          onSubmit={(e) =>
                            handleAddSensor(e, field.id)
                          }
                          style={{ marginTop: "16px" }}
                        >
                          <label>Sensor ID</label>

                          <input
                            required
                            placeholder="Example: SENSOR002"
                            value={additionalSensor.sensorId}
                            onChange={(e) =>
                              setAdditionalSensor({
                                ...additionalSensor,
                                sensorId: e.target.value,
                              })
                            }
                          />

                          <label>Sensor type</label>

                          <select
                            required
                            value={additionalSensor.sensorType}
                            onChange={(e) =>
                              setAdditionalSensor({
                                ...additionalSensor,
                                sensorType: e.target.value as SensorType,
                              })
                            }
                          >
                            <option value="soil_moisture">
                              Soil moisture (%)
                            </option>
                            <option value="air_temperature">
                              Air temperature (°C)
                            </option>
                            <option value="air_humidity">
                              Air humidity (%)
                            </option>
                            <option value="soil_temperature">
                              Soil temperature (°C)
                            </option>
                            <option value="rainfall">Rainfall (mm)</option>
                            <option value="soil_ph">Soil pH</option>
                          </select>

                          <button
                            type="submit"
                            className="primary-button full-button"
                            disabled={loading}
                          >
                            {loading ? "Adding sensor..." : "Save sensor"}
                          </button>
                        </form>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </section>

</>
)}
{tab === "sensors" && (
<>
            {/* SENSOR STATUS */}
            <section className="sensor-section">
              <div className="section-heading left-heading">
                <span className="eyebrow">LIVE DATA OVERVIEW</span>
                <h2>{t.sensorStatus}</h2>
                <p>
                  Registered sensors and their latest readings.
                </p>
              </div>

              <div className="sensor-grid">
                {allSensors.length > 0 ? (
                  allSensors.map((sensor) => {
                    const sensorReading = readings.find(
                      (reading) =>
                        reading.sensor_id === sensor.sensor_id
                    );

                    return (
                      <div className="sensor-card" key={sensor.id}>
                        <span>{sensor.fieldName}</span>

                        <strong>
                          {sensorReading
                            ? `${sensorReading.value} ${sensorReading.unit}`
                            : "No reading"}
                        </strong>

                        <small>
                          ● {sensor.sensor_id}
                          {sensorReading
                            ? " · Backend"
                            : " · Waiting for data"}
                        </small>
                      </div>
                    );
                  })
                ) : (
                  <p>No registered sensors found yet.</p>
                )}
              </div>
            </section>

            {/* SENSOR READING INPUT */}
            <section className="farm-details-card">
              <div>
                <span className="eyebrow">SENSOR DATA</span>
                <h2>Save a sensor reading</h2>
                <p>
                  Enter a measurement for your selected sensor.
                </p>
              </div>

              <form onSubmit={submitReading}>
                <label>Select registered sensor</label>

                <select
                  required
                  value={selectedSensor}
                  onChange={(e) => {
                    setSelectedSensor(e.target.value);
                    setReadingValue("");
                  }}
                >
                  <option value="">Choose a sensor</option>

                  {allSensors.map((sensor) => (
                    <option
                      key={sensor.id}
                      value={sensor.sensor_id}
                    >
                      {sensor.sensor_id} — {sensor.fieldName} —{" "}
                      {
                        SENSOR_DETAILS[
                          sensor.sensor_type || "soil_moisture"
                        ].label
                      }
                    </option>
                  ))}
                </select>

                <label>
                  {selectedSensor
                    ? `${selectedSensorDetails.label} (${selectedSensorDetails.unit})`
                    : "Sensor measurement"}
                </label>

                <input
                  required
                  type="number"
                  min={selectedSensorDetails.min}
                  max={selectedSensorDetails.max}
                  step="0.01"
                  placeholder={
                    selectedSensor
                      ? `Enter ${selectedSensorDetails.label.toLowerCase()}`
                      : "Select a sensor first"
                  }
                  value={readingValue}
                  disabled={!selectedSensor}
                  onChange={(e) =>
                    setReadingValue(e.target.value)
                  }
                />

                <label>Reading date and time</label>

                <input
                  required
                  type="datetime-local"
                  value={recordedAt}
                  onChange={(e) =>
                    setRecordedAt(e.target.value)
                  }
                />

                <button
                  className="primary-button full-button"
                  type="submit"
                  disabled={
                    loading || allSensors.length === 0
                  }
                >
                  {loading ? "Saving..." : "Save Reading"}
                </button>
              </form>
            </section>

            {/* SAVED SENSOR READINGS */}
            <section className="farm-details-card">
              <div>
                <span className="eyebrow">DATABASE</span>
                <h2>Recent sensor readings</h2>
                <p>Readings retrieved from PostgreSQL.</p>
              </div>

              {readings.length === 0 ? (
                <p>No sensor readings have been saved yet.</p>
              ) : (
                <div style={{ overflowX: "auto" }}>
                  <table className="readings-table">
                    <thead>
                      <tr>
                        <th>Sensor ID</th>
                        <th>Farm</th>
                        <th>Field</th>
                        <th>Sensor type</th>
                        <th>Reading</th>
                        <th>Date and time</th>
                      </tr>
                    </thead>

                    <tbody>
                      {readings.slice(0, 10).map((reading) => (
                        <tr key={reading.id}>
                          <td>{reading.sensor_id}</td>
                          <td>{reading.farm_name}</td>
                          <td>{reading.field_name}</td>
                          <td>
                            {SENSOR_DETAILS[reading.sensor_type].label}
                          </td>
                          <td>
                            {reading.value} {reading.unit}
                          </td>
                          <td>
                            {new Date(
                              reading.recorded_at
                            ).toLocaleString()}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <button
                className="text-button"
                type="button"
                onClick={loadData}
              >
                Refresh readings ↻
              </button>
            </section>

</>
)}
{tab === "monitor" && (
<>
            {/* MONITORING SECTION */}
            <MonitoringSection fields={fields} language={language} t={t} />

</>
)}
          </div>
        </div>
      )}
    </main>
  );
}