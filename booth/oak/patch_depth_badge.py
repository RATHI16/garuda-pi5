#!/usr/bin/env python3
"""Opt-in patch: the tracker's STEREO DEPTH badge may read "VALIDATED +/-N cm", but ONLY when a
depth-validation record exists for THIS camera calibration and the reading is inside the
distance range that was tape-checked. Without a record (or outside the range, or after the
calibration id changes) the badge stays exactly as before: UNVALIDATED.

The record (hosts/pi5/demo/depth_validation.json) is written only by make_depth_validation.py
from a passing oak_tape.py validation set. This patch never writes that record.

  python3 patch_depth_badge.py ROOT            apply   (ROOT = folder containing hosts/pi5)
  python3 patch_depth_badge.py ROOT --revert   restore the .orig copies
Each patched file is backed up once as <file>.orig. Safe to re-run.
"""
import shutil
import sys
from pathlib import Path

MARK = "/*depth-validation-badge*/"
EDITS = {
    "hosts/pi5/demo/controller.js": [
        ("function rangeReadout(s,id,fresh,caps){",
         MARK + "\n// Badge upgrade only from a tape-validation record for this calibration id and range.\n"
         "function depthValidated(val,st){\n"
         "  if(!val||typeof val.calibration_id!=='string'||!val.calibration_id||!st||st.calibration_id!==val.calibration_id)return null;\n"
         "  if(!finite(val.min_m)||!finite(val.max_m)||!finite(val.tol_m)||!(val.tol_m>0)||!(val.min_m<val.max_m))return null;\n"
         "  if(!finite(st.z_m)||st.z_m<val.min_m||st.z_m>val.max_m)return null;\n"
         "  return 'VALIDATED ±'+Math.round(val.tol_m*100)+' cm';\n"
         "}\n"
         "function rangeReadout(s,id,fresh,caps,val){"),
        ("out.value=st.z_m.toFixed(2)+' m';out.ok=true;}}",
         "out.value=st.z_m.toFixed(2)+' m';out.ok=true;const v=depthValidated(val,st);if(v)out.badge=v;}}"),
        ("capabilities,rangeReadout,", "capabilities,rangeReadout,depthValidated,"),
    ],
    "hosts/pi5/demo/app.js": [
        ("let S=null,cal=null,",
         MARK + "let depthVal=null;fetch('/demo/depth_validation.json',{cache:'no-store'})"
         ".then(r=>r.ok?r.json():null).then(j=>{depthVal=j;}).catch(()=>{});\nlet S=null,cal=null,"),
        ("Garuda.rangeReadout(S,F.id,fresh,caps)", "Garuda.rangeReadout(S,F.id,fresh,caps,depthVal)"),
    ],
    "hosts/pi5/mono_demo.py": [
        ('    "/demo/cloud.js": ("cloud.js", "text/javascript"),\n}',
         '    "/demo/cloud.js": ("cloud.js", "text/javascript"),\n'
         '    "/demo/depth_validation.json": ("depth_validation.json", "application/json"),  # ' + MARK + '\n}'),
        ("    name, mime = entry\n    return mime, (ROOT / name).read_bytes()",
         "    name, mime = entry\n    if not (ROOT / name).is_file():\n        return None\n"
         "    return mime, (ROOT / name).read_bytes()"),
    ],
}


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).expanduser()
    revert = "--revert" in sys.argv[2:]
    for rel, edits in EDITS.items():
        f = root / rel
        if not f.is_file():
            sys.exit(f"FAIL {f} not found (ROOT must contain hosts/pi5)")
        orig = f.with_name(f.name + ".orig")
        if revert:
            if orig.is_file():
                shutil.copy2(orig, f)
                print(f"  restored {rel}")
            continue
        text = f.read_text()
        if MARK in text:
            print(f"  already patched {rel}")
            continue
        for old, _ in edits:
            if text.count(old) != 1:
                sys.exit(f"FAIL {rel}: expected text found {text.count(old)}x, not 1 - this copy differs; "
                         "nothing changed in this file")
        for old, new in edits:
            text = text.replace(old, new)
        if not orig.exists():
            shutil.copy2(f, orig)
        f.write_text(text)
        print(f"  patched {rel}")
    print("DONE. Restart: sudo systemctl restart garuda-mono ; then Ctrl+F5 on /demo")


if __name__ == "__main__":
    main()
