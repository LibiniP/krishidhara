"""Switches the monitoring charts to Recharts, adds colour-coded field status cards, a water-use chart and (?) help tooltips.

Run from the PROJECT ROOT (the folder that holds backend and frontend):   python apply_charts_tips.py
- Saves a .before_charts copy of every file it changes. To undo, copy those files back.
- If an expected line is not found, that file is left untouched and the script tells you which line.
"""
import os, re, shutil, sys

APP = os.path.join("frontend", "app")
MON = os.path.join(APP, "MonitoringSection.tsx")
ADV = os.path.join(APP, "IrrigationAdvice.tsx")
ALR = os.path.join(APP, "AlertsPanel.tsx")
PKG = os.path.join("frontend", "package.json")
bad = []


def backup(p):
    b = p + ".before_charts"
    if not os.path.exists(b):
        shutil.copy2(p, b)


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    backup(p)
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(s)


# ---- 1. MonitoringSection: drop the hand-drawn Chart, use MetricChart (Recharts) ----
if os.path.exists(MON):
    s = read(MON)
    if "MetricChart" in s:
        print("MonitoringSection: already updated")
    else:
        a = s.find("function Chart({")
        b = s.find("export default function MonitoringSection")
        ok = a != -1 and b > a
        keys = {"monMoisture": "chartMoisture", "monTemp": "chartTemp", "monHumidity": "chartHumidity", "monRain": "chartRain"}
        for k in keys:
            ok = ok and ("<Chart title={t.%s}" % k) in s
        if not ok:
            bad.append("MonitoringSection.tsx: could not find the Chart function or the four <Chart title={t.mon...}> lines")
        else:
            s = s[:a] + s[b:]
            for k, tip in keys.items():
                s = s.replace(
                    "<Chart title={t.%s}" % k,
                    '<MetricChart help={<HelpTip id="%s" language={language} align="right" />} title={t.%s}' % (tip, k),
                )
            a1 = '{fields.length === 0 && <p className="weather-note">{t.monNoField}</p>}'
            a2 = '{data && <p className="demo-disclaimer">{t.monNote}</p>}'
            s = s.replace(
                'import { useTranslatedMap } from "./useSarvam";',
                'import { useTranslatedMap } from "./useSarvam";\nimport MetricChart from "./MetricChart";\nimport HelpTip from "./HelpTip";\nimport FieldStatusCards from "./FieldStatusCards";\nimport WaterUsageChart from "./WaterUsageChart";',
                1,
            )
            if "import MetricChart" not in s:
                bad.append("MonitoringSection.tsx: could not find the useSarvam import line")
            elif s.count(a1) != 1 or s.count(a2) != 1:
                bad.append("MonitoringSection.tsx: could not find the 'monNoField' line or the 'monNote' line")
            else:
                s = s.replace(a1, "<FieldStatusCards fields={fields} language={language} />\n      " + a1, 1)
                s = s.replace(a2, "{fields.length > 0 && <WaterUsageChart fieldId={selected} language={language} />}\n      " + a2, 1)
                write(MON, s)
                print("MonitoringSection: Recharts charts, status cards, water-use chart, 4 help buttons added")
else:
    bad.append("MonitoringSection.tsx not found at " + MON)

# ---- 2. IrrigationAdvice: help buttons on method, confidence, feedback ----
if os.path.exists(ADV):
    s = read(ADV)
    if "HelpTip" in s:
        print("IrrigationAdvice: already updated")
    else:
        edits = [
            ("          {t.schedMethod}\n", '          {t.schedMethod}\n          <HelpTip id="method" language={language} align="right" />\n'),
            ("<span>{t.confidence}</span>", '<span>{t.confidence}<HelpTip id="confidence" language={language} /></span>'),
            ("<span>{t.didYouTitle}</span>", '<span>{t.didYouTitle}<HelpTip id="feedback" language={language} align="right" /></span>'),
        ]
        missing = [e[0].strip() for e in edits if s.count(e[0]) != 1]
        imp = re.search(r'^import .*useSarvam.*$', s, re.M)
        if missing or not imp:
            bad.append("IrrigationAdvice.tsx: could not find " + ", ".join(missing or ["the useSarvam import"]))
        else:
            for old, new in edits:
                s = s.replace(old, new, 1)
            s = s[: imp.end()] + '\nimport HelpTip from "./HelpTip";' + s[imp.end():]
            write(ADV, s)
            print("IrrigationAdvice: 3 help buttons added")
else:
    bad.append("IrrigationAdvice.tsx not found at " + ADV)

# ---- 2b. AlertsPanel: help button next to the alerts title ----
if os.path.exists(ALR):
    s = read(ALR)
    old_t = "<h2>{t.alTitle}</h2>"
    imp = re.search(r'^import .*"\./i18n";$', s, re.M)
    if "HelpTip" in s:
        print("AlertsPanel: already updated")
    elif s.count(old_t) != 1 or not imp:
        bad.append("AlertsPanel.tsx: could not find '<h2>{t.alTitle}</h2>' or the i18n import")
    else:
        s = s.replace(old_t, '<h2>{t.alTitle}<HelpTip id="alertLevels" language={language} align="right" /></h2>', 1)
        s = s[: imp.end()] + '\nimport HelpTip from "./HelpTip";' + s[imp.end():]
        write(ALR, s)
        print("AlertsPanel: help button added")
else:
    bad.append("AlertsPanel.tsx not found at " + ALR)

# ---- 3. package.json: add recharts ----
if os.path.exists(PKG):
    s = read(PKG)
    if '"recharts"' in s:
        print("package.json: recharts already listed")
    elif '"dependencies": {' in s:
        s = re.sub(r'("dependencies": \{\s*\n)', r'\1    "recharts": "^2.15.4",\n', s, count=1)
        write(PKG, s)
        print("package.json: recharts added")
    else:
        bad.append('package.json: no "dependencies" block found')
else:
    bad.append("package.json not found at " + PKG)

print()
if bad:
    print("PROBLEMS (those files were NOT changed):")
    for b in bad:
        print("  -", b)
    sys.exit(1)
print("Done. Next:  cd frontend ; npm install   (updates package-lock.json), then rebuild Docker.")
