"""Reproduce every result in the paper. Figures, tables and logs go to results/.

Usage: python run_all.py   (a few minutes; most of it is the reliability splits)
"""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOGS = ROOT / "results" / "logs"
MUFASAA = "data/external/MUFaSAA.zip"
# (script, arguments, file it cannot run without)
STEPS = [
    ("study_summary.py", [], None),
    ("perception_averages.py", [], None),
    ("fit_ratings.py", [], None),                      # the steps below read its output
    ("combine_with_mufasaa.py", [], MUFASAA),          # and this one's
    ("validity.py", [], None),                         # skips checks on its own
    ("estimate_reliability.py", ["--save"], None),
    ("pairwise_correlations.py", ["--save"], None),
    ("attribute_correlations.py", ["--save"], MUFASAA),
    ("attribute_correlations.py", ["--as-published", "--save"], MUFASAA),
    ("coder_agreement.py", [], None),
    ("feature_effects.py", ["--save"], MUFASAA),
    ("figure1_spectrum.py", [], None),
    ("figure5_extremes.py", ["--save"], None),
    ("regularization_sensitivity.py", ["--save"], None),
]

LOGS.mkdir(parents=True, exist_ok=True)
env = {**os.environ, "MPLBACKEND": "Agg", "PYTHONIOENCODING": "utf-8"}
failed = False
for script, args, needs in STEPS:
    name = "_".join([Path(script).stem] + [a.strip("-") for a in args if a != "--save"])
    if needs and not (ROOT / needs).exists():
        print(f"skip {name}: needs {needs} (see data/external/README.md)")
        continue
    start = time.time()
    run = subprocess.run([sys.executable, str(ROOT / "analysis" / script), *args],
                         capture_output=True, text=True, encoding="utf-8", env=env, cwd=ROOT)
    # Logs are meant to be shared, so keep this machine's paths out of them.
    (LOGS / f"{name}.txt").write_text((run.stdout + run.stderr).replace(str(ROOT) + os.sep, ""),
                                      encoding="utf-8")
    print(f"{'ok  ' if run.returncode == 0 else 'FAIL'} {name} ({time.time() - start:.0f}s)")
    failed |= run.returncode != 0
sys.exit(failed)
