"""Adds the bottom navigation tabs to app/page.tsx.

Run once from the frontend folder:   python patch_page_tabs.py app/page.tsx
It makes a backup first (page.tsx.bak) and does nothing if the tabs are already added.
"""
import shutil
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else "app/page.tsx"
s = open(PATH, encoding="utf-8").read()

if "BottomNav" in s:
    print("Tabs are already added - nothing to do.")
    sys.exit(0)
shutil.copy(PATH, PATH + ".bak")


def line_start(text, marker, after=0):
    i = text.find(marker, after)
    if i < 0:
        sys.exit(f"Could not find: {marker}\nNothing was changed (backup is {PATH}.bak).")
    return text.rfind("\n", 0, i) + 1


def replace_once(text, old, new):
    if old not in text:
        sys.exit(f"Could not find:\n{old}\nNothing was changed (backup is {PATH}.bak).")
    return text.replace(old, new, 1)


# ---- 1. imports ----
s = replace_once(s, 'import type { LanguageName } from "./i18n";',
                 'import type { LanguageName } from "./i18n";\nimport BottomNav from "./BottomNav";\nimport type { TabId } from "./BottomNav";')
if 'import AlertControls from "./AlertControls";' not in s:
    s = replace_once(s, 'import BottomNav from "./BottomNav";',
                     'import AlertControls from "./AlertControls";\nimport BottomNav from "./BottomNav";')

# ---- 2. state ----
s = replace_once(s, '  const [language, setLanguage] = useState<LanguageName>("English");',
                 '''  const [language, setLanguage] = useState<LanguageName>("English");

  // Which section of the dashboard is open (bottom navigation)
  const [tab, setTabState] = useState<TabId>("home");
  function setTab(next: TabId) {
    setTabState(next);
    window.scrollTo({ top: 0 });
  }''')
s = replace_once(s, "function logout() {\n    clearAuthSession();", "function logout() {\n    clearAuthSession();\n    setTabState(\"home\");")

# ---- 3. bell / settings icons in the top bar ----
new_controls = '<AlertControls fields={fields} language={language} t={t} onViewAll={() => setTab("alerts")} />'
if "<AlertControls" in s:
    a = s.index("<AlertControls")
    b = s.index("/>", a) + 2
    s = s[:a] + new_controls + s[b:]
else:
    s = replace_once(s,
        '<LanguageSelector language={language} setLanguage={changeLanguage} />\n\n              <span className="nav-welcome">',
        '<LanguageSelector language={language} setLanguage={changeLanguage} />\n\n              ' + new_controls + '\n\n              <span className="nav-welcome">')

# ---- 4. wrap every section in its tab ----
DASH = s.index('{screen === "dashboard" && (')           # only touch the dashboard part
alerts_marker = "{/* ALERTS, NOTIFICATIONS AND REPORT */}"
alerts_at = alerts_marker if alerts_marker in s else "<AlertsPanel"

# (position of the line, text to put before it)
def op(tab):  return f'{{tab === "{tab}" && (\n<>\n'
CL = "</>\n)}\n"

hero_start = line_start(s, '<header className="dashboard-heading dashboard-hero">', DASH)
hero_end = s.index("\n", s.index("</header>", hero_start)) + 1

points = [
    (hero_start, op("home")),
    (hero_end, CL),
    (line_start(s, "{/* FARM WEATHER */}", DASH), op("home")),
    (line_start(s, "{/* ADD FIELD */}", DASH), CL + op("fields")),
    (line_start(s, "{/* AI IRRIGATION ADVISOR */}", DASH), CL + op("advice")),
    (line_start(s, alerts_at, DASH), CL + op("alerts")),
    (line_start(s, "{/* ASK KRISHIDHARA", DASH), CL + '<BottomNav tab={tab} setTab={setTab} t={t} />\n'),
    (line_start(s, "{/* FIELD AND SENSOR MANAGEMENT */}", DASH), op("fields")),
    (line_start(s, "{/* SENSOR STATUS */}", DASH), CL + op("sensors")),
    (line_start(s, "{/* MONITORING SECTION */}", DASH), CL + op("monitor")),
    (line_start(s, '<footer className="footer dashboard-footer">', DASH), CL),
]
points.sort(key=lambda p: p[0], reverse=True)
for pos, text in points:
    s = s[:pos] + text + s[pos:]

open(PATH, "w", encoding="utf-8").write(s)
print("Done. Backup saved as", PATH + ".bak")
