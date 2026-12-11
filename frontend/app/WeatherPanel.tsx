"use client";

import { useState } from "react";
import type { FarmWeather } from "./api";
import type { LanguageName, Strings } from "./i18n";
import { useTranslatedMap } from "./useSarvam";

type Props = {
  weather: FarmWeather | null;
  loading: boolean;
  error: string;
  updatedAt: string;
  onRefresh: () => void;
  t: Strings;
  language: LanguageName;
  formatDate: (iso: string) => string;
};

const icon = {
  width: 20,
  height: 20,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.8,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
  "aria-hidden": true,
};

function DropIcon() {
  return (
    <svg {...icon}>
      <path d="M12 3c3.5 4.4 6 7.4 6 10.5a6 6 0 0 1-12 0C6 10.4 8.5 7.4 12 3z" />
    </svg>
  );
}

function WindIcon() {
  return (
    <svg {...icon}>
      <path d="M3 9h11a3 3 0 1 0-3-3M3 15h15a3 3 0 1 1-3 3M3 12h7" />
    </svg>
  );
}

function RainIcon() {
  return (
    <svg {...icon}>
      <path d="M7 15a4 4 0 0 1-.4-8A5.5 5.5 0 0 1 17.3 6.6 4 4 0 0 1 17 15" />
      <path d="M9 18l-1 3M13 18l-1 3M17 18l-1 3" />
    </svg>
  );
}

// Farm weather: current conditions plus the 3-hourly forecast.
// Weather descriptions arrive in English from OpenWeatherMap; Sarvam AI translates them.
export default function WeatherPanel({
  weather,
  loading,
  error,
  updatedAt,
  onRefresh,
  t,
  language,
  formatDate,
}: Props) {
  const [showAll, setShowAll] = useState(false);

  const conditions = weather
    ? Array.from(
        new Set(
          [weather.current_weather.condition, ...weather.forecast.map((f) => f.condition)].filter(
            Boolean
          )
        )
      )
    : [];
  const words = useTranslatedMap(conditions, language);
  const say = (text: string) => words[text] ?? text;

  return (
    <section className="overview-card weather-panel">
      <div className="weather-head">
        <div>
          <h2>{t.weatherTitle}</h2>
          <p>
            {weather?.farm_name || t.yourFarm}
            {weather?.farm_location ? ` · ${weather.farm_location}` : ""}
          </p>
        </div>
        <span className="live-chip">
          <i aria-hidden="true" />
          {t.liveApi}
        </span>
      </div>

      {loading && <p className="weather-note">{t.fetchingWeather}</p>}
      {error && <p className="error-message">{error}</p>}

      {weather && (
        <>
          <div className="weather-now">
            <div className="weather-temp">
              <strong>{weather.current_weather.temperature.toFixed(1)}°C</strong>
              <span>{say(weather.current_weather.condition)}</span>
              <small>
                {t.feelsLike} {weather.current_weather.feels_like.toFixed(1)}°C
              </small>
            </div>

            <div className="weather-metrics">
              <div>
                <DropIcon />
                <strong>{weather.current_weather.humidity}%</strong>
                <span>{t.humidity}</span>
              </div>
              <div>
                <WindIcon />
                <strong>{weather.current_weather.wind_speed.toFixed(1)} m/s</strong>
                <span>{t.wind}</span>
              </div>
              <div>
                <RainIcon />
                <strong>{weather.current_weather.rainfall_mm} mm</strong>
                <span>{t.rain1h}</span>
              </div>
            </div>
          </div>

          <div className="forecast-block">
            <h3>{t.upcoming}</h3>
            <p className="weather-note">{t.every3h}</p>

            {weather.forecast.length === 0 ? (
              <p className="weather-note">{t.forecastUnavailable}</p>
            ) : (
              <>
                <div className="forecast-strip">
                  {weather.forecast
                    .slice(0, showAll ? weather.forecast.length : 5)
                    .map((item) => (
                      <div className="forecast-cell" key={item.datetime}>
                        <span className="forecast-time">{formatDate(item.datetime)}</span>
                        <strong>{item.temperature.toFixed(1)}°C</strong>
                        <span className="forecast-cond">{say(item.condition)}</span>

                        <div
                          className="rain-meter"
                          role="img"
                          aria-label={`${t.rainChance} ${item.rain_probability}%`}
                        >
                          <b style={{ width: `${Math.min(100, item.rain_probability)}%` }} />
                        </div>
                        <div className="forecast-foot">
                          <span>{item.humidity}%</span>
                          <span>
                            {t.rainChance} {item.rain_probability}%
                          </span>
                        </div>
                      </div>
                    ))}
                </div>

                {weather.forecast.length > 5 && (
                  <button
                    type="button"
                    className="forecast-toggle"
                    onClick={() => setShowAll(!showAll)}
                  >
                    {showAll
                      ? `${t.showLess} ↑`
                      : `${t.viewFull} (${weather.forecast.length}) ↓`}
                  </button>
                )}
              </>
            )}
          </div>

          <div className="weather-foot">
            <div>
              <p>{t.source}</p>
              <p>
                {t.fetchedAt}: {updatedAt || "—"}
              </p>
            </div>
            <button type="button" className="text-button" disabled={loading} onClick={onRefresh}>
              {loading ? t.refreshing : t.refreshWeather}
            </button>
          </div>
        </>
      )}

      {!weather && !loading && !error && <p className="weather-note">{t.weatherUnavailable}</p>}
    </section>
  );
}