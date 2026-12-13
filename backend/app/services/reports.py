"""Field report: CSV and PDF built from readings, alerts and advice history."""
import csv
import io
import json
from datetime import datetime, timedelta, timezone

from app import config

from sqlalchemy.orm import Session

from app.alert_models import Alert
from app.models import Field, Sensor, SensorReading

try:  # advice history is optional so the report still works without it
    from app.advice_models import AdviceLog
except Exception:  # pragma: no cover
    AdviceLog = None


def collect(db: Session, field: Field, days: int) -> dict:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    readings = (db.query(SensorReading, Sensor).join(Sensor, SensorReading.sensor_id == Sensor.id)
                .filter(Sensor.field_id == field.id, SensorReading.recorded_at >= since)
                .order_by(SensorReading.recorded_at).all())
    rows = []
    for r, s in readings:
        v = r.reading_value if r.reading_value is not None else r.soil_moisture
        rows.append({"time": r.recorded_at, "sensor": s.sensor_id, "type": s.sensor_type,
                     "value": v, "unit": r.unit or ("%" if s.sensor_type == "soil_moisture" else "")})
    alerts = (db.query(Alert).filter(Alert.field_id == field.id, Alert.created_at >= since)
              .order_by(Alert.created_at).all())
    advice = []
    if AdviceLog is not None:
        advice = (db.query(AdviceLog).filter(AdviceLog.field_id == field.id, AdviceLog.created_at >= since)
                  .order_by(AdviceLog.created_at).all())
    moist = [x["value"] for x in rows if x["type"] == "soil_moisture" and x["value"] is not None]
    summary = {
        "readings": len(rows),
        "moisture_min": min(moist) if moist else None,
        "moisture_avg": sum(moist) / len(moist) if moist else None,
        "moisture_max": max(moist) if moist else None,
        "alerts": len(alerts),
        "critical_alerts": sum(1 for a in alerts if a.severity == "critical"),
        "advice_given": len(advice),
        # Followed = the farmer did what the advice said (irrigate -> "irrigated", wait -> "skipped").
        "advice_answered": sum(1 for a in advice if getattr(a, "feedback", None) in ("irrigated", "skipped")),
        "advice_followed": sum(1 for a in advice if (a.irrigation_required and getattr(a, "feedback", None) == "irrigated")
                               or (not a.irrigation_required and getattr(a, "feedback", None) == "skipped")),
    }
    return {"readings": rows, "alerts": alerts, "advice": advice, "summary": summary, "days": days}


def _local_tz() -> timezone:
    """Report times are shown in this offset (default +05:30, India). Set REPORT_UTC_OFFSET_MINUTES in .env to change."""
    return timezone(timedelta(minutes=config.REPORT_UTC_OFFSET_MINUTES))


def tz_label() -> str:
    m = config.REPORT_UTC_OFFSET_MINUTES
    sign = "+" if m >= 0 else "-"
    return f"UTC{sign}{abs(m) // 60:02d}:{abs(m) % 60:02d}"


def _fmt(dt) -> str:
    if not dt:
        return ""
    if dt.tzinfo is None:           # databases such as SQLite return naive times; ours are stored in UTC
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(_local_tz()).strftime("%Y-%m-%d %H:%M")


def build_csv(field: Field, data: dict) -> bytes:
    """One flat file: a record_type column says whether a row is a reading, alert or advice."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["record_type", "time", "field", "crop", "name_or_kind", "value", "unit_or_severity", "notes"])
    for r in data["readings"]:
        w.writerow(["reading", _fmt(r["time"]), field.name, field.crop_type, f"{r['sensor']} ({r['type']})",
                    "" if r["value"] is None else r["value"], r["unit"], ""])
    for a in data["alerts"]:
        w.writerow(["alert", _fmt(a.created_at), field.name, field.crop_type, a.kind,
                    "" if a.value is None else round(a.value, 2), a.severity, a.message])
    for a in data["advice"]:
        w.writerow(["advice", _fmt(a.created_at), field.name, field.crop_type,
                    "irrigate" if a.irrigation_required else "wait",
                    "" if a.recommended_amount_mm is None else a.recommended_amount_mm, "mm",
                    f"{a.reason or ''} | farmer: {a.feedback or 'no answer'}"])
    return ("﻿" + buf.getvalue()).encode("utf-8")   # BOM so Excel opens it correctly


def build_pdf(field: Field, farmer_name: str, data: dict) -> bytes:
    from reportlab.graphics.charts.lineplots import LinePlot
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    from reportlab.lib.styles import ParagraphStyle
    green = colors.HexColor("#34794b")
    st = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=st["BodyText"], fontSize=8, leading=10)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.6 * cm,
                            bottomMargin=1.6 * cm, title=f"Field report - {field.name}")
    sm = data["summary"]
    el = [Paragraph("KrishiDhara - Field Report", st["Title"]),
          Paragraph(f"Generated {datetime.now(_local_tz()):%d %b %Y %H:%M} ({tz_label()}) | Last {data['days']} days | Farmer: {farmer_name}", st["Normal"]),
          Spacer(1, 10)]

    def table(rows, widths, head=True):
        t = Table(rows, colWidths=widths, repeatRows=1 if head else 0)
        style = [("FONTSIZE", (0, 0), (-1, -1), 8), ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                 ("VALIGN", (0, 0), (-1, -1), "TOP")]
        if head:
            style += [("BACKGROUND", (0, 0), (-1, 0), green), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
        t.setStyle(TableStyle(style))
        return t

    el.append(Paragraph("Field details", st["Heading2"]))
    el.append(table([["Field", field.name], ["Crop", field.crop_type], ["Growth stage", field.growth_stage],
                     ["Soil type", field.soil_type], ["Area", f"{field.area} acres"],
                     ["Location", field.location]], [4 * cm, 13 * cm], head=False))

    f1 = lambda v: "-" if v is None else f"{v:.1f}%"
    el.append(Paragraph("Summary", st["Heading2"]))
    el.append(table([["Sensor readings", sm["readings"]],
                     ["Soil moisture (min / avg / max)", f"{f1(sm['moisture_min'])} / {f1(sm['moisture_avg'])} / {f1(sm['moisture_max'])}"],
                     ["Alerts (critical)", f"{sm['alerts']} ({sm['critical_alerts']})"],
                     ["Advice followed", f"{sm['advice_followed']} of {sm['advice_answered']} answered ({sm['advice_given']} given)"]],
                    [7 * cm, 10 * cm], head=False))

    pts = [(i, x["value"]) for i, x in enumerate(r for r in data["readings"] if r["type"] == "soil_moisture" and r["value"] is not None)]
    if len(pts) >= 2:
        el.append(Paragraph("Soil moisture over time", st["Heading2"]))
        d = Drawing(480, 150)
        lp = LinePlot()
        lp.x, lp.y, lp.width, lp.height = 35, 20, 430, 115
        lp.data = [pts]
        lp.lines[0].strokeColor = green
        lp.lines[0].strokeWidth = 1.5
        lp.yValueAxis.valueMin, lp.yValueAxis.valueMax = 0, 100
        lp.xValueAxis.visible = False
        d.add(lp)
        el.append(d)

    el.append(Paragraph("Alerts", st["Heading2"]))
    if data["alerts"]:
        rows = [[f"Time ({tz_label()})", "Severity", "Type", "Message"]] + [
            [_fmt(a.created_at), a.severity, a.kind, Paragraph(a.message, small)] for a in data["alerts"][-40:]]
        el.append(table(rows, [3 * cm, 2 * cm, 3 * cm, 9 * cm]))
    else:
        el.append(Paragraph("No alerts in this period.", st["Normal"]))

    el.append(Paragraph("Irrigation advice", st["Heading2"]))
    if data["advice"]:
        rows = [[f"Time ({tz_label()})", "Advice", "Amount", "Farmer"]] + [
            [_fmt(a.created_at), "Irrigate" if a.irrigation_required else "Wait",
             f"{a.recommended_amount_mm or 0:.0f} mm", {"irrigated": "Irrigated", "skipped": "Skipped"}.get(a.feedback, "No answer")]
            for a in data["advice"][-40:]]
        el.append(table(rows, [4 * cm, 3 * cm, 3 * cm, 7 * cm]))
    else:
        el.append(Paragraph("No advice recorded in this period.", st["Normal"]))

    el.append(Spacer(1, 10))
    el.append(Paragraph("Soil moisture is from the field's sensors. Advice comes from a machine-learning model trained "
                        "partly on simulated crop rules; treat it as guidance.", st["Italic"]))
    doc.build(el)
    return buf.getvalue()
