"""Re-measures every number the README states, from a fresh Snowpark run in local testing mode.

    python tools/prove.py           print the numbers
    python tools/prove.py --check   also exit 1 if a number differs from the README
"""
import json
import pathlib
import subprocess
import sys
import tempfile
import time
import os

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONWARNINGS="ignore")

# The numbers as written in README.md ("Measured numbers").
README_NUMBERS = {
    "days loaded": "2,922",
    "snow days New York": "93",
    "snow days Seattle": "26",
    "frost days New York": "294",
    "frost days Seattle": "88",
    "longest frost run New York": "38 days (2015-01-25 to 2015-03-03)",
    "longest frost run Seattle": "13 days (2013-01-10 to 2013-01-22)",
    "snow rule threshold": "6 C",
    "2015 snow days found": "17 of 20",
    "2015 false alarms": "11",
    "2015 precision": "0.61",
    "2015 recall": "0.85",
}


def measure():
    with tempfile.TemporaryDirectory() as tmp:
        t0 = time.perf_counter()
        subprocess.run([sys.executable, "-m", "snowday.pipeline", "--out", tmp], cwd=ROOT, check=True,
                       capture_output=True, env=ENV)
        seconds = time.perf_counter() - t0
        s = json.loads(pathlib.Path(tmp, "summary.json").read_text(encoding="utf-8"))
    r = s["snow_rule"]
    lf = s["longest_freeze"]
    got = {
        "days loaded": f"{s['rows_loaded']:,}",
        "snow days New York": str(s["snow_days"]["New York"]),
        "snow days Seattle": str(s["snow_days"]["Seattle"]),
        "frost days New York": str(s["frost_days"]["New York"]),
        "frost days Seattle": str(s["frost_days"]["Seattle"]),
        "longest frost run New York": f"{lf['New York']['days']} days ({lf['New York']['start']} to {lf['New York']['end']})",
        "longest frost run Seattle": f"{lf['Seattle']['days']} days ({lf['Seattle']['start']} to {lf['Seattle']['end']})",
        "snow rule threshold": f"{r['picked_threshold_c']:g} C",
        "2015 snow days found": f"{r['test_tp']} of {r['test_tp'] + r['test_fn']}",
        "2015 false alarms": str(r["test_fp"]),
        "2015 precision": f"{r['test_precision']:.2f}",
        "2015 recall": f"{r['test_recall']:.2f}",
    }
    return got, seconds


def main():
    got, seconds = measure()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    bad = []
    for k, v in got.items():
        ok = README_NUMBERS[k] == v and v in readme
        bad += [] if ok else [k]
        print(f"{'same' if ok else 'DIFF'}  {k}: {v}")
    print(f"pipeline run took {seconds:.1f} s (not compared: depends on the computer)")
    print(f"{len(got) - len(bad)} of {len(got)} README numbers re-measured and equal")
    if "--check" in sys.argv and bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
