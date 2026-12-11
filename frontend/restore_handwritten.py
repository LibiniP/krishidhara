"""Puts your original hand-written Hindi and Kannada back into i18n.ts, keeps the new English voice labels,
and tells sarvamUi.ts which sentences are NOT hand-written (only those are asked from Sarvam AI).

Run from the frontend folder:
    python restore_handwritten.py app\\i18n.ts app\\i18n.backup.ts
  1st file = the i18n.ts you have now (after apply_sarvam_only.py)
  2nd file = the copy that still has your Hindi and Kannada (the i18n.backup.ts you made before running that script)
A copy of the current file is saved as i18n.before_restore.ts. Safe to run twice.
"""
import re
import shutil
import sys

cur_path = sys.argv[1] if len(sys.argv) > 1 else "app/i18n.ts"
old_path = sys.argv[2] if len(sys.argv) > 2 else "app/i18n.backup.ts"
cur = open(cur_path, encoding="utf-8").read()
old = open(old_path, encoding="utf-8").read()
shutil.copyfile(cur_path, cur_path.replace("i18n.ts", "i18n.before_restore.ts"))

BLOCK = r"^const {n}: Strings = \{{(.*?)^\}};\n"
bodies = {}
for name in ("hi", "kn"):
    m = re.search(BLOCK.format(n=name), old, flags=re.S | re.M)
    if not m or len(m.group(1)) < 2000:
        sys.exit(f"The backup file has no hand-written '{name}' block. Pick the file that still has your Hindi/Kannada.")
    bodies[name] = m.group(1)

# take out any hi/kn blocks and the old translations object / helpers from the current file
cur = re.sub(r"^const (hi|kn): Strings = \{.*?^\};\n\n?", "", cur, flags=re.S | re.M)
cur = re.sub(r"^// Hindi and Kannada are not written here\..*?\n", "", cur, flags=re.M)
cur = re.sub(r"^export const ENGLISH_STRINGS: Strings = en;\n\n?", "", cur, flags=re.M)
cur = re.sub(r"^export const HANDWRITTEN_KEYS.*?^\};\n\n?", "", cur, flags=re.S | re.M)
cur = re.sub(r"^export const translations: Record<LanguageName, Strings> = \{.*?^\};\n", "@@TRANSLATIONS@@\n", cur, flags=re.S | re.M)
if "@@TRANSLATIONS@@" not in cur:
    sys.exit("Could not find the translations object in the current i18n.ts.")

keys = {n: re.findall(r"^  (\w+):", bodies[n], flags=re.M) for n in bodies}
new = (
    "// Your own Hindi and Kannada (hand-written). Anything missing falls back to English and, for those sentences only,\n"
    "// sarvamUi.ts asks Sarvam AI for the translation.\n"
    f"const hi: Strings = {{\n  ...en,{bodies['hi']}}};\n\n"
    f"const kn: Strings = {{\n  ...en,{bodies['kn']}}};\n\n"
    "export const ENGLISH_STRINGS: Strings = en;\n\n"
    "// Which sentences are hand-written. Sarvam AI is asked only for the others.\n"
    "export const HANDWRITTEN_KEYS: Record<\"Hindi\" | \"Kannada\", string[]> = {\n"
    f"  Hindi: {keys['hi']!r},\n  Kannada: {keys['kn']!r},\n}};\n\n"
    "export const translations: Record<LanguageName, Strings> = {\n  English: en,\n  Hindi: hi,\n  Kannada: kn,\n};\n"
).replace("'", '"')
cur = cur.replace("@@TRANSLATIONS@@\n", new)
open(cur_path, "w", encoding="utf-8").write(cur)
print(f"restored: Hindi {len(keys['hi'])} sentences, Kannada {len(keys['kn'])} sentences. Backup of the file you had: i18n.before_restore.ts")
