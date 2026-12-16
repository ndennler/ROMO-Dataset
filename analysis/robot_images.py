"""Shared thumbnail handling for the robot gallery figures.

The files in images/ are composites: two views of the robot side by
side, followed by a human or hand silhouette for scale. Figures that want a
single clean front view have to cut that apart, and sizing the result needs
care, so both pieces live here rather than being copied per figure.

Used by figure1_spectrum.py and figure5_extremes.py.
"""

import csv

import matplotlib.image as mpimg
import numpy as np
from matplotlib.offsetbox import OffsetImage


def load_image_map(robots_csv):
    """{lowercased robot name: image filename} from data/robots.csv."""
    with open(robots_csv, newline="") as f:
        return {row["name"].strip().lower(): row["image"].strip()
                for row in csv.DictReader(f)}


def ink_mask(img, tol=0.98):
    """Boolean mask of non-white pixels, for float or uint8 images."""
    grey = img[..., :3].mean(axis=2) if img.ndim == 3 else img
    if grey.max() > 1.0:                      # uint8 rather than float
        grey = grey / 255.0
    return grey < tol


def subject_spans(img, max_gap_frac=0.02):
    """Column spans of each separated subject in a composite, left to right.

    A span ends at a whitespace gutter wider than max_gap_frac of the image.
    Raising it merges neighbouring views; lowering it risks splitting one
    subject at an internal gap (between an arm and a torso, say). The default
    suits most of the set; tune it per image where the views nearly touch.
    """
    has_ink = ink_mask(img).any(axis=0)
    max_gap = max(2, int(img.shape[1] * max_gap_frac))
    spans, start, end, gap = [], None, None, 0
    for col, inked in enumerate(has_ink):
        if inked:
            if start is None:
                start = col
            end, gap = col, 0
        elif start is not None:
            gap += 1
            if gap > max_gap:
                spans.append((start, end))
                start, gap = None, 0
    if start is not None:
        spans.append((start, end))
    return spans


def nth_subject(img, view=0, max_gap_frac=0.02):
    """Crop to one view of a composite -- 0 is the leftmost.

    The source images run two views of the robot then a human or hand
    silhouette for scale, so view 0 and 1 are the robot and the last span is
    usually the scale reference. Out-of-range indices clamp to the last span.
    Rows are trimmed too, so the result is sized by the subject rather than by
    its padding.
    """
    spans = subject_spans(img, max_gap_frac)
    if not spans:
        return img
    start, end = spans[min(view, len(spans) - 1)]
    cropped = img[:, start:end + 1]
    rows = np.where(ink_mask(cropped).any(axis=1))[0]
    return cropped[rows[0]:rows[-1] + 1] if rows.size else cropped


def load_thumbnail(image_path, box_w_pt, box_h_pt, view=0, max_gap_frac=0.02):
    """One robot view, scaled to fit a box given in points.

    Zoom is computed per image rather than fixed: one zoom for all makes
    thumbnails collide whenever the subjects differ in size. OffsetImage scales
    in points, not pixels, which is why the box is in points.
    """
    try:
        img = mpimg.imread(image_path)
    except Exception:
        return None
    img = nth_subject(img, view, max_gap_frac)
    zoom = min(box_w_pt / img.shape[1], box_h_pt / img.shape[0])
    return OffsetImage(img, zoom=zoom)
