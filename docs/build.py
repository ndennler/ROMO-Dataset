"""Build the project page's data and robot thumbnails from this repository.

Run this after the scores or results change. The page text is in docs/index.html.

Output:  docs/data.js, docs/robots/*.jpg, docs/robots.webp, docs/robots.jpg, docs/preview.png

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
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "analysis"))
from feature_effects import canonical_robot, short_label  # noqa: E402
from robot_images import ink_mask, subject_spans  # noqa: E402

AXES = {"robomorphism": "Robot-likeness", "anthropomorphism": "Human-likeness",
        "zoomorphism": "Animal-likeness", "mechanomorphism": "Machine-likeness"}

CELL, SHEET_COLUMNS = 160, 15      # docs/page.js uses the same numbers

# Pictures whose views touch: where the first one ends, as a fraction of the width.
FIRST_VIEW_ENDS = {"Aibo": .336, "Aibo (1999)": .36, "ApriPoko": .264, "Baxter": .475, "Diego-san": .35,
                   "Furhat": .518, "Handle": .631,
                   "HRP-4": .515, "Leonardo": .5, "MiRo": .434, "Sanbot Nano": .3, "Smartbird": .45}
# Where the first view starts, as a fraction of the height, if the next one reaches over it.
FIRST_VIEW_TOPS = {"Handle": .195}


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
    if name in FIRST_VIEW_ENDS:
        crop = crop[int(FIRST_VIEW_TOPS.get(name, 0) * crop.shape[0]):, :int(FIRST_VIEW_ENDS[name] * crop.shape[1])]
        rows = np.where(ink_mask(crop).any(axis=1))[0]
        crop = crop[rows[0]:rows[-1] + 1]
    return crop


def cut_out(picture):
    """Make the white around the robot transparent, so that lines behind it are hidden.

    Only white that reaches the edge of the picture is background. Closing small
    breaks in the outline first keeps it from leaking into white robots.
    """
    ink = np.pad(np.asarray(picture).min(axis=2) < 248, 8)
    ink = ndimage.binary_closing(ink, iterations=3)
    solid = ndimage.binary_fill_holes(ink)[8:-8, 8:-8]
    out = picture.convert("RGBA")
    out.putalpha(Image.fromarray(np.uint8(solid * 255)))
    return out


def robots():
    with open(ROOT / "data" / "pl_ratings.csv", newline="") as f:
        scores = {r["robotName"]: r for r in csv.DictReader(f)}
    (DOCS / "robots").mkdir(exist_ok=True)
    out = []
    # All the small pictures in one file, so the chart needs a single download. The video uses the .jpg.
    sheet = Image.new("RGB", (SHEET_COLUMNS * CELL, -(-len(scores) // SHEET_COLUMNS) * CELL), "white")
    cutouts = Image.new("RGBA", sheet.size, (255, 255, 255, 0))
    with open(ROOT / "data" / "robots.csv", newline="") as f:
        for row in csv.DictReader(f):
            name, image = row["name"], row["image"].strip()
            picture = Image.open(ROOT / "images" / image).convert("RGB")
            picture = Image.fromarray(first_view(np.asarray(picture), name))
            picture.thumbnail((420, 420))
            picture.save(DOCS / "robots" / image, quality=82, optimize=True)
            cutout = cut_out(picture)
            picture.thumbnail((CELL - 4, CELL - 4))
            cutout = cutout.resize(picture.size, Image.Resampling.LANCZOS)
            row_number, column = divmod(len(out), SHEET_COLUMNS)
            corner = (column * CELL + (CELL - picture.width) // 2, row_number * CELL + (CELL - picture.height) // 2)
            sheet.paste(picture, corner)
            cutouts.paste(cutout, corner)
            out.append({"name": name, "image": image, "link": row["link"].strip(),
                        "scores": [float(scores[name][f"{a}_rating"]) for a in AXES]})
    sheet.save(DOCS / "robots.jpg", quality=82, optimize=True)
    cutouts.save(DOCS / "robots.webp", quality=85, method=6)
    return out


# What each feature means: data/feature_definitions.csv and, for the features from
# MUFaSAA, the FeatureExplanation.csv that comes with it, reworded as sentences.
DEFINITIONS = {
    "Hard exterior": "The robot appears to have a hard exterior.",
    "Plastic exterior": "The robot appears to have any visible plastic part.",
    "Can move": "The robot can move from place to place, rather than being stationary.",
    "High shoulder-waist ratio": "The robot’s waist is much smaller than its shoulders.",
    "Humanoid embodiment": "The robot has human-like features, such as two arms, two legs, or hair.",
    "High waist-hip ratio": "The robot’s waist is much smaller than its hips.",
    "Mechanical embodiment": "The robot has mechanical parts, such as exposed wires, wheels, or motors.",
    "High shoulder-hip ratio": "The robot’s shoulders are much larger than its hips, like an upside-down triangle.",
    "Furry": "The robot has a furry embodiment.",
    "Hair follicles": "The robot has hair on its head.",
    "Rubber/silicone exterior": "The robot appears to have any visible rubber or silicone part.",
    "Eyelashes": "The robot has eyelashes of any kind.",
    "Lips": "The robot has any kind of lips.",
    "Cheeks/blush": "The robot has cheeks or blush, either on a screen or as a physical part.",
    "Zoomorphic embodiment": "The robot has animal-like parts, such as animal ears, a tail, or wings.",
    "Matte body": "The robot’s body is matte, not shiny.",
}
SHOWN = 8      # features in each direction


def features(robots):
    """The largest significant yes/no features: [name, robots with it, robots without it,
    difference in mean score, definition, one 1, 0, or - (not coded) per robot]."""
    text = (ROOT / "results" / "robomorphism_features_table.md").read_text()
    rows = re.findall(r"^(\S.*?)\s+&\s+(\d+)/(\d+) &\s+\$([+-][\d.]+)\$ &.*textbf\{\*\}.*$", text, re.M)
    rows.sort(key=lambda r: -float(r[3]))
    with open(ROOT / "data" / "romo_descriptors.csv", newline="") as f:
        coded = {r["Robot"].lower().strip(): {short_label(k): v for k, v in r.items()} for r in csv.DictReader(f)}
    out = []
    for name, a, b, d in rows[:SHOWN] + rows[-SHOWN:]:
        values = [coded[canonical_robot(r["name"])][name].strip() or "-" for r in robots]
        means = [np.mean([r["scores"][0] for r, v in zip(robots, values) if v == x]) for x in "10"]
        assert (values.count("1"), values.count("0")) == (int(a), int(b)), name
        assert abs(means[0] - means[1] - float(d)) < .06, name
        out.append([name, int(a), int(b), float(d), DEFINITIONS[name], "".join(values)])
    return out


def correlations():
    """{axis label: {attribute: [r, stars]}}"""
    text = (ROOT / "results" / "logs" / "attribute_correlations.txt").read_text()
    out = {}
    for label, block in re.findall(r"=== (.+?) vs\. .*?===\n(.*?)\n\n", text, re.S):
        out[label] = {k: [float(r), s] for k, r, s in
                      re.findall(r"^\s*(\S.*?)\s{2,}([+-]\.\d+)(\**)\s", block, re.M)}
    return out


everyone = robots()
data = {"axes": list(AXES.values()), "robots": everyone, "features": features(everyone),
        "correlations": correlations()}
assert len(data["robots"]) == 201 and all(len(c) == 10 for c in data["correlations"].values())
(DOCS / "data.js").write_text("// Made by build.py\nwindow.ROMO = " + json.dumps(data, ensure_ascii=False) + ";\n",
                              encoding="utf-8")
shutil.copy(ROOT / "results" / "figures" / "figure1_spectrum.png", DOCS / "preview.png")
print(f"{len(data['robots'])} robots, {len(data['features'])} features")
