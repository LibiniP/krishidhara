# KrishiDhara – irrigation ML add-on

## Run
    pip install -r requirements_additions.txt
    cd ml && python preprocess.py ../data/raw && python train_model.py   # rebuilds dataset + model + reports/
Put the 5 raw CSVs (Belagavi open-meteo + the sm_*.csv files) in data/raw/.

## Install into backend
Copy backend_patch/app/* over backend/app/ (main.py, routes/auth.py, routes/weather.py are patched copies;
routes/predict.py, services/predictor.py, services/irrigation_common.py, ml_models/ are new).
Add env_additions.txt lines to .env. Endpoint: POST /predict/{field_id} (JWT). Body optional (soil_moisture, forecast_rainfall_mm ...).

## Honest description of the data (use this in the report)
Weather, ET0 and soil temp are REAL (soil moisture is a weather-model estimate) (Open-Meteo, Belagavi, 2015-25). Crop/stage/soil assignment and the
irrigate/no-irrigate label + amount are SIMULATED from agronomic rules (crop x stage threshold, rain-forecast skip, 5% noise),
calibrated to your sample file. State soil-moisture CSVs were used to check the sensor range; CSISA trial data for timing context.
The model learns the policy; accuracy ~94% measures agreement with that policy on unseen years, not field-proven savings.

## Frontend
frontend/farm-theme.css -> append to globals.css; frontend/IrrigationAdvice.tsx + api-additions.ts + layout.tsx (Viewport fix).
In page.tsx: import IrrigationAdvicePanel from "./IrrigationAdvice"; and add <IrrigationAdvicePanel fields={fields} weather={weather} /> just before the {/* FIELD AND SENSOR MANAGEMENT */} section.
Excel: reports/krishidhara_irrigation_dataset.xlsx (sheet "Real vs Simulated" explains every column).
