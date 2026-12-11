"""Adds one label (alSeenList) to i18n.ts.  Run from the folder that holds i18n.ts:  python add_seen_list_string.py i18n.ts"""
import json
import sys

EN = {"alSeenList": "Seen, not fixed yet"}
HI = {"alSeenList": "देख लिया, अभी ठीक नहीं"}
KN = {"alSeenList": "ನೋಡಿದ್ದೀರಿ, ಇನ್ನೂ ಸರಿಯಾಗಿಲ್ಲ"}

PATH = sys.argv[1] if len(sys.argv) > 1 else "app/i18n.ts"
s = open(PATH, encoding="utf-8").read()
if "alSeenList:" in s:
    print("Already added - nothing to do.")
    sys.exit(0)
parts = s.split("  advNote:")
assert len(parts) == 4, f"expected 3 'advNote:' entries, found {len(parts) - 1}"
out = parts[0]
for d, rest in zip((EN, HI, KN), parts[1:]):
    out += "".join(f"  {k}: {json.dumps(v, ensure_ascii=False)},\n" for k, v in d.items()) + "  advNote:" + rest
open(PATH, "w", encoding="utf-8").write(out)
print(1)
