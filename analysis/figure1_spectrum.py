"""Seven robots along the robot-likeness axis (Figure 1).

The printed figure was laid out by hand; this shows the same robots and scores.

Inputs:  data/pl_ratings.csv, data/robots.csv, images/
Output:  results/figures/figure1_spectrum.png

Usage:
    python analysis/figure1_spectrum.py
"""

import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.offsetbox import AnnotationBbox

from robot_images import load_image_map, load_thumbnail

ROOT = Path(__file__).parent.parent
OUT = ROOT / "results" / "figures" / "figure1_spectrum.png"
LABELS = {"UR": "UR5"}      # the data calls this robot "UR"
ROBOTS = ["Geminoid DK", "Kiwi", "UR", "Moxie", "Kirobo", "Kobian", "Toro"]

with open(ROOT / "data" / "pl_ratings.csv", newline="") as f:
    scores = {r["robotName"].lower(): float(r["robomorphism_rating"]) for r in csv.DictReader(f)}
images = load_image_map(ROOT / "data" / "robots.csv")

fig, ax = plt.subplots(figsize=(10, 3.6))
for x, name in enumerate(ROBOTS):
    thumb = load_thumbnail(ROOT / "images" / images[name.lower()], 78, 118)
    ax.add_artist(AnnotationBbox(thumb, (x, 0.5), frameon=False))
    ax.text(x, 1.16, LABELS.get(name, name), ha="center", fontsize=11)
    ax.text(x, 1.04, f"{scores[name.lower()]:.0f}", ha="center", fontsize=11,
            color="#d6336c", fontweight="bold")
    print(f"{name:<12} {scores[name.lower()]:5.1f}")
ax.annotate("", xy=(6.5, -0.12), xytext=(-0.5, -0.12),
            arrowprops={"arrowstyle": "<->", "color": "#FF91AF", "lw": 4})
ax.text(-0.5, -0.28, "Least robot-like", color="#d6336c", fontsize=11, fontweight="bold")
ax.text(6.5, -0.28, "Most robot-like", color="#d6336c", fontsize=11, fontweight="bold", ha="right")
ax.set(xlim=(-0.6, 6.6), ylim=(-0.35, 1.28))
ax.axis("off")
OUT.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT, dpi=200, bbox_inches="tight", facecolor="white")
