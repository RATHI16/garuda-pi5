#!/usr/bin/env python3
"""Write the tracker's depth-validation record ONLY if a held-out oak_tape.py validation set passes.

  python3 make_depth_validation.py ROOT TAPE_DIR --tol-m 0.10 [--min-recordings 3] [--min-frames 50]
     ROOT     = folder containing hosts/pi5 and bench/oak_tape.py
     TAPE_DIR = the --out folder used with oak_tape.py collect (tune + validate recordings)
  python3 make_depth_validation.py ROOT --remove     delete the record (badge back to UNVALIDATED)

PASS needs ALL of: validation not refused by oak_tape (held-out check), >= --min-recordings
validation recordings with a tape value, none mixed, each with >= --min-frames ok frames, ONE
calibration id across all of them, and |median stereo z - tape| <= --tol-m in every one.
Choose --tol-m BEFORE looking at the numbers. The record covers only the tape range tested
(min..max validation tape distance) and only that calibration id; a new camera, mount or
calibration needs a new validation. The differences are measured from the tape reference you
recorded (optical zero point not separately verified) - the record says so.
"""
import argparse
import datetime
import importlib.util
import json
import sys
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("root")
    p.add_argument("tape_dir", nargs="?")
    p.add_argument("--tol-m", type=float)
    p.add_argument("--min-recordings", type=int, default=3)
    p.add_argument("--min-frames", type=int, default=50)
    p.add_argument("--remove", action="store_true")
    a = p.parse_args()
    root = Path(a.root).expanduser()
    out = root / "hosts/pi5/demo/depth_validation.json"
    if a.remove:
        out.unlink(missing_ok=True)
        print("record removed: badge shows UNVALIDATED (Ctrl+F5 on /demo)")
        return
    if not a.tape_dir or a.tol_m is None or not (0 < a.tol_m <= 1.0):
        sys.exit("need TAPE_DIR and --tol-m (0 < tol <= 1.0 m)")
    spec = importlib.util.spec_from_file_location("oak_tape", root / "bench/oak_tape.py")
    tape = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tape)
    records = [json.loads(f.read_text()) for f in sorted(Path(a.tape_dir).expanduser().glob("*.json"))]
    res = tape.score(records, "validate")

    fails = []
    if res.get("refused"):
        fails.append(f"oak_tape refused the validation set: {res['refused']}")
    recs = res.get("recordings", [])
    if len(recs) < a.min_recordings:
        fails.append(f"only {len(recs)} validation recordings with a tape value (need {a.min_recordings})")
    cal_ids = set()
    rows = []
    for r in recs:
        diff = r.get("z_minus_tape_m", r.get("unverified_difference_m"))
        rows.append((r["label"], r.get("tape_m"), (r.get("z_m") or {}).get("median"), diff, r.get("ok_frames")))
        cal_ids.update(r.get("calibration_ids", []))
        if r.get("mixed"):
            fails.append(f"{r['label']}: mixed ({', '.join(r['mixed_reasons'])})")
        if (r.get("ok_frames") or 0) < a.min_frames:
            fails.append(f"{r['label']}: {r.get('ok_frames')} ok frames (need {a.min_frames})")
        if diff is None:
            fails.append(f"{r['label']}: no difference computed")
        elif abs(diff) > a.tol_m:
            fails.append(f"{r['label']}: |{diff:+.3f}| m > tolerance {a.tol_m} m")
    cal_ids.discard("None")
    if len(cal_ids) != 1:
        fails.append(f"need exactly one calibration id across the set, saw {sorted(cal_ids)}")

    print(f"{'label':10} {'tape m':>7} {'stereo m':>9} {'diff m':>8} {'frames':>7}")
    for lab, t, z, d, n in rows:
        print(f"{lab:10} {t if t is not None else '-':>7} {z if z is None else round(z, 3):>9} "
              f"{d if d is None else round(d, 3):>8} {n:>7}")
    if fails:
        out.unlink(missing_ok=True)
        print("\nFAIL - record NOT written (badge stays UNVALIDATED):")
        for f in fails:
            print("  -", f)
        sys.exit(1)
    tapes = [r["tape_m"] for r in recs]
    record = {
        "calibration_id": cal_ids.pop(),
        "min_m": min(tapes), "max_m": max(tapes), "tol_m": a.tol_m,
        "largest_abs_difference_m": max(abs(r[3]) for r in rows),
        "validation_labels": [r[0] for r in rows],
        "tape_references": sorted({str(r.get("tape_reference")) for r in recs}),
        "evidence_dir": str(Path(a.tape_dir).expanduser().resolve()),
        "created": datetime.datetime.now().isoformat(timespec="seconds"),
        "scope": "selected-person stereo z vs tape, this calibration id and tape range only; "
                 "optical zero point not separately verified",
    }
    out.write_text(json.dumps(record, indent=1))
    print(f"\nPASS - wrote {out}\n  badge: VALIDATED ±{round(a.tol_m * 100)} cm for "
          f"{record['min_m']}-{record['max_m']} m, calibration {record['calibration_id']}")
    print("Ctrl+F5 on /demo (no restart needed)")


if __name__ == "__main__":
    main()
