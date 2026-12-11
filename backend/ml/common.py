"""Shared agronomy constants + feature list for the irrigation model."""
# Exactly the options offered in the PWA dropdowns
CROPS = ["Rice", "Wheat", "Maize", "Sugarcane", "Cotton", "Vegetables", "Fruits", "Other"]
STAGES = ["Germination", "Seedling", "Vegetative", "Flowering", "Fruiting", "Maturity"]
SOILS = ["Clay", "Sandy", "Loamy", "Black Soil", "Red Soil", "Other"]


# Irrigate when moisture falls below this fraction of field capacity.
# Higher for water-loving crops (rice) and sensitive stages (flowering/fruiting).
CROP_TRIGGER = {"Rice": 0.90, "Wheat": 0.72, "Maize": 0.75, "Sugarcane": 0.78, "Cotton": 0.68, "Vegetables": 0.80, "Fruits": 0.74, "Other": 0.72}
# Sensor reading (%) corresponding to field capacity; calibrated to the team sample file (irrigate below ~35-50%)
SENSOR_AT_FC = 55
# Sandy soils drain fast (irrigate earlier); clay/black hold water
SOIL_ADJ = {"Sandy": 0.05, "Red Soil": 0.02, "Loamy": 0.0, "Other": 0.0, "Clay": -0.03, "Black Soil": -0.03}
STAGE_ADJ = {"Germination": 0.05, "Seedling": 0.03, "Vegetative": 0.0, "Flowering": 0.08,
             "Fruiting": 0.06, "Maturity": -0.12}
# Effective root-zone depth in mm per stage (used for irrigation amount)
ROOT_DEPTH_MM = {"Germination": 150, "Seedling": 250, "Vegetative": 400, "Flowering": 500,
                 "Fruiting": 500, "Maturity": 450}

CAT = ["crop_type", "growth_stage", "soil_type"]
NUM = ["field_area_acres", "soil_moisture", "soil_temperature", "air_temperature", "air_humidity",
       "rainfall_mm", "forecast_rainfall_mm", "wind_speed", "forecast_temperature", "et0_mm", "hour"]
FEATURES = CAT + NUM
