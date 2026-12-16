"""Build the project page's data and robot thumbnails from this repository.

Run this after the scores or results change. The page text is in docs/index.html.

Output:  docs/data.js, docs/robots/*.jpg, docs/preview.png

Usage:
    python docs/build.py
"""
import csv
import json
import re
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "analysis"))
from robot_images import ink_mask, subject_spans  # noqa: E402

AXES = {"robomorphism": "Robot-likeness", "anthropomorphism": "Human-likeness",
        "zoomorphism": "Animal-likeness", "mechanomorphism": "Machine-likeness"}

# Pictures whose views touch: where the first one ends, as a fraction of the width.
FIRST_VIEW_ENDS = {"Aibo": .30, "Aibo (1999)": .36, "ApriPoko": .245, "Baxter": .475, "Diego-san": .375,
                   "HRP-4": .515, "Leonardo": .5, "Sanbot Nano": .3, "Smartbird": .45}


def first_view(img, name):
    """Crop to the leftmost view of the robot, without the scale silhouette.

    Views that nearly touch come out as one wide crop, so narrow the gap that
    separates them until the crop is no longer much wider than it is tall.
    """
    for gap in (0.02, 0.01, 0.005, 0.002):
        spans = [s for s in subject_spans(img, gap) if s[1] - s[0] > 0.04 * img.shape[1]]
        crop = img[:, spans[0][0]:spans[0][1] + 1]
        rows = np.where(ink_mask(crop).any(axis=1))[0]
        crop = crop[rows[0]:rows[-1] + 1]
        if crop.shape[1] < 1.9 * crop.shape[0]:
            break
    return crop[:, :int(FIRST_VIEW_ENDS.get(name, 1) * crop.shape[1])]


def robots():
    with open(ROOT / "data" / "pl_ratings.csv", newline="") as f:
        scores = {r["robotName"]: r for r in csv.DictReader(f)}
    (DOCS / "robots").mkdir(exist_ok=True)
    out = []
    with open(ROOT / "data" / "robots.csv", newline="") as f:
        for row in csv.DictReader(f):
            name, image = row["name"], row["image"].strip()
            picture = Image.open(ROOT / "images" / image).convert("RGB")
            picture = Image.fromarray(first_view(np.asarray(picture), name))
            picture.thumbnail((420, 420))
            picture.save(DOCS / "robots" / image, quality=82, optimize=True)
            out.append({"name": name, "image": image, "link": row["link"].strip(),
                        "scores": [float(scores[name][f"{a}_rating"]) for a in AXES]})
    return out


def features():
    """Significant yes/no features: [name, robots with it, robots without it, difference in mean score]."""
    text = (ROOT / "results" / "robomorphism_features_table.md").read_text()
    rows = re.findall(r"^(\S.*?)\s+&\s+(\d+)/(\d+) &\s+\$([+-][\d.]+)\$ &.*textbf\{\*\}.*$", text, re.M)
    return [[name, int(a), int(b), float(d)] for name, a, b, d in rows]


def correlations():
    """{axis label: {attribute: [r, stars]}}"""
    text = (ROOT / "results" / "logs" / "attribute_correlations.txt").read_text()
    out = {}
    for label, block in re.findall(r"=== (.+?) vs\. .*?===\n(.*?)\n\n", text, re.S):
        out[label] = {k: [float(r), s] for k, r, s in
                      re.findall(r"^\s*(\S.*?)\s{2,}([+-]\.\d+)(\**)\s", block, re.M)}
    return out


data = {"axes": list(AXES.values()), "robots": robots(), "features": features(),
        "correlations": correlations()}
assert len(data["robots"]) == 201 and all(len(c) == 10 for c in data["correlations"].values())
(DOCS / "data.js").write_text("// Made by build.py\nwindow.ROMO = " + json.dumps(data, ensure_ascii=False) + ";\n",
                              encoding="utf-8")
shutil.copy(ROOT / "results" / "figures" / "figure1_spectrum.png", DOCS / "preview.png")
print(f"{len(data['robots'])} robots, {len(data['features'])} features")
