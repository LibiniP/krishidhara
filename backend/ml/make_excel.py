"""Export the dataset to Excel with a provenance sheet (what is real vs simulated)."""
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).parent.parent
df = pd.read_csv(ROOT / "data/combined_irrigation_dataset.csv")

# column -> (status, explanation)
PROV = {
 "record_id": ("Generated", "Row counter."),
 "field_id": ("SIMULATED", "Virtual field number. 80 imaginary fields, 10 per crop."),
 "timestamp": ("REAL", "Real date/hour from the Belagavi weather record (2015-2025)."),
 "crop_type": ("SIMULATED", "Assigned by us (equal share per crop) - NOT a real crop observed on that date, so season is not realistic."),
 "growth_stage": ("SIMULATED", "Randomly drawn per row; not tied to a real sowing date."),
 "soil_type": ("SIMULATED", "Randomly assigned to each virtual field."),
 "field_area_acres": ("SIMULATED", "Random 0.5-5 acres per virtual field."),
 "soil_moisture": ("PARTLY REAL", "Based on Open-Meteo's modelled soil moisture (7-28 cm) for Belagavi, rescaled to a 0-100% sensor scale + random sensor noise. It is a weather-model estimate, NOT a physical sensor reading."),
 "soil_temperature": ("REAL", "Open-Meteo soil temperature (0-7 cm), Belagavi (model reanalysis)."),
 "air_temperature": ("REAL", "Open-Meteo 2 m air temperature, Belagavi."),
 "air_humidity": ("REAL", "Open-Meteo relative humidity, Belagavi."),
 "rainfall_mm": ("REAL", "Sum of real rain in the previous 24 h."),
 "forecast_rainfall_mm": ("REAL (hindsight)", "Actual rain that fell in the next 24 h, used as a perfect forecast. A real forecast would be less accurate."),
 "wind_speed": ("REAL", "Open-Meteo 10 m wind converted to m/s."),
 "forecast_temperature": ("REAL (hindsight)", "Actual max temperature in the next 24 h, used as a perfect forecast."),
 "et0_mm": ("REAL", "FAO evapotranspiration for the previous 24 h (Open-Meteo)."),
 "hour": ("REAL", "Hour of the reading (6, 8, 14 or 17)."),
 "irrigation_required": ("SIMULATED (label)", "Produced by our agronomy rule: crop x growth-stage x soil threshold, skipped if >=5 mm rain is coming, with 5% random flips. Not recorded from any farmer."),
 "irrigation_amount_mm": ("SIMULATED (label)", "Calculated from the moisture deficit, root depth and ET0 by formula, capped at 60 mm."),
}
prov = pd.DataFrame([(c, *PROV[c]) for c in df.columns], columns=["Column", "Status", "What it is"])

used = pd.DataFrame([
 ("open-meteo_Belagavi_Karnataka.csv", "USED AS REAL INPUT", "Source of every weather / ET0 / soil value above."),
 ("sm_Karnataka_2018, sm_Maharashtra_2020, sm_Tamilnadu_2020, sm_Telangana_2020", "USED FOR CHECK ONLY", "District soil-moisture %; used to confirm our sensor range (5th-95th percentile 8.6-43.4%) is realistic. Rows are not copied in."),
 ("irrigation_prediction_dataset_sample.csv", "USED FOR CALIBRATION", "20 rows; irrigation thresholds (~35-50% moisture) tuned so the model agrees with it (20/20)."),
 ("CSISA irrigation trial, CSISA rice 2018, india_district_crop_dataset", "NOT USED", "Not used in this model (they describe yields/agronomy, not irrigation decisions per reading)."),
], columns=["File", "How used", "Notes"])

summary = pd.DataFrame({"Item": ["Total rows", "Crops (equal rows each)", "Weather years", "Irrigate = 1 share", "Real weather columns", "Simulated columns"],
  "Value": [len(df), ", ".join(sorted(df.crop_type.unique())), f"{df.timestamp.min()[:10]} to {df.timestamp.max()[:10]}", f"{df.irrigation_required.mean():.1%}",
            "timestamp, soil_temperature, air_temperature, air_humidity, rainfall_mm, wind_speed, et0_mm, hour (+2 hindsight forecasts)",
            "crop, growth stage, soil type, area, field id, irrigation label + amount (soil_moisture is partly real)"]})

out = ROOT / "reports/krishidhara_irrigation_dataset.xlsx"
with pd.ExcelWriter(out, engine="openpyxl") as w:
    summary.to_excel(w, "Summary", index=False)
    prov.to_excel(w, "Real vs Simulated", index=False)
    used.to_excel(w, "Source files", index=False)
    df.to_excel(w, "Dataset", index=False)

wb = load_workbook(out)
colour = lambda s: "C8E6C9" if s.startswith("REAL") else ("FFF9C4" if s.startswith("PARTLY") else "FFCDD2" if s.startswith("SIM") else "E0E0E0")
for ws in wb:
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="2E7D32")
    ws.freeze_panes = "A2"
    for i, col in enumerate(ws.columns, 1):
        ws.column_dimensions[get_column_letter(i)].width = min(60, max(12, max(len(str(c.value or "")) for c in list(col)[:50]) + 2))
ws = wb["Real vs Simulated"]
for r in ws.iter_rows(min_row=2):
    r[1].fill = PatternFill("solid", fgColor=colour(r[1].value)); r[2].alignment = Alignment(wrap_text=True)
ws.column_dimensions["C"].width = 90
d = wb["Dataset"]
hdr = {c.value: c for c in d[1]}
for name, (status, _) in PROV.items():
    hdr[name].fill = PatternFill("solid", fgColor={"C8E6C9": "2E7D32", "FFF9C4": "9E9D24", "FFCDD2": "C62828", "E0E0E0": "616161"}[colour(status)])
wb.save(out); print(out, len(df))
