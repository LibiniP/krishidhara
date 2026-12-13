"""Phone / Laptop view with a phone-shaped frame, available from the very first page.

Run from the PROJECT ROOT (the folder that holds backend and frontend):   python apply_phone_frame.py
- Saves a .before_phoneframe copy of every file it changes. To undo, copy those files back.
- Removes the old emoji toggle from the dashboard top bar (the new one works on every page).
- If an expected line is not found, that file is left untouched and the script says which line."""
import os, re, shutil, sys

APP = os.path.join("frontend", "app")
LAY, PAGE, OLD = (os.path.join(APP, n) for n in ("layout.tsx", "page.tsx", "ViewToggle.tsx"))
for need in ("DeviceShell.tsx", "deviceshell.css"):
    if not os.path.exists(os.path.join(APP, need)):
        sys.exit("Missing %s. Unzip phone_frame.zip into the project root first." % need)
bad = []


def read(p):
    return open(p, encoding="utf-8").read()


todo = []


def write(p, s):  # queued: nothing is written unless every file checks out
    todo.append((p, s))


# 1. layout.tsx: wrap the page in DeviceShell
if not os.path.exists(LAY):
    bad.append("layout.tsx not found")
else:
    s = read(LAY)
    if "DeviceShell" in s:
        print("layout.tsx: already updated")
    elif s.count("{children}") != 1:
        bad.append("layout.tsx: expected exactly one '{children}' inside <body> (found %d)" % s.count("{children}"))
    else:
        s = s.replace("{children}", "<DeviceShell>{children}</DeviceShell>", 1)
        m = list(re.finditer(r'^import .*;\s*$', s, re.M))
        if not m:
            bad.append("layout.tsx: no import lines found")
        else:
            s = s[: m[-1].end()] + '\nimport DeviceShell from "./DeviceShell";' + s[m[-1].end():]
            write(LAY, s)
            print("layout.tsx: DeviceShell will be added")

# 2. page.tsx: remove the old emoji toggle (import and the <ViewToggle /> tag)
if not os.path.exists(PAGE):
    bad.append("page.tsx not found")
else:
    s = read(PAGE)
    if "ViewToggle" not in s:
        print("page.tsx: old toggle already removed")
    else:
        imp = re.findall(r'^[ \t]*import ViewToggle from "\./ViewToggle";[ \t]*\r?\n', s, re.M)
        tag = re.findall(r'^[ \t]*<ViewToggle />[ \t]*\r?\n', s, re.M)
        if len(imp) != 1 or len(tag) != 1:
            bad.append("page.tsx: expected the ViewToggle import and one <ViewToggle /> line (found %d import, %d tag)" % (len(imp), len(tag)))
        else:
            s = s.replace(imp[0], "", 1).replace(tag[0], "", 1)
            write(PAGE, s)
            print("page.tsx: old toggle will be removed")

# 3. write everything, and move the old component out of the way (kept as a backup)
if not bad:
    for p, s in todo:
        b = p + ".before_phoneframe"
        if not os.path.exists(b):
            shutil.copy2(p, b)
        open(p, "w", encoding="utf-8", newline="").write(s)
    if os.path.exists(OLD):
        os.replace(OLD, OLD + ".before_phoneframe")
        print("ViewToggle.tsx: renamed to ViewToggle.tsx.before_phoneframe")

print()
if bad:
    print("PROBLEMS - nothing was changed:")
    for b in bad:
        print("  -", b)
    sys.exit(1)
print("Done. Rebuild:  docker compose -p backend up -d --build frontend   then press Ctrl+Shift+R.")
