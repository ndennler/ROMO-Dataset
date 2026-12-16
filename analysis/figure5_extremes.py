"""Portrait figure of robots sampled from the top and bottom <morphism> decile.

Figure 5 of the paper. Samples --count robots from each decile so
the figure fits a single column: two 2-column blocks side by side, most-
<morphism> on the left, least on the right.

Sampling rather than taking the strict extremes keeps the figure from being
dominated by near-duplicates -- the very bottom of the robomorphism scale is
several seated Geminoid androids, which say the same thing four times. --seed
makes the draw reproducible; change it for a different sample.

Thumbnails are cropped to the robot's first view -- the source images are
composites with a second view and a scale silhouette -- via robot_images.py.

Inputs:  data/pl_ratings.csv (or bt via --ratings), data/robots.csv,
         images/
Outputs: plot (or --save -> results/figures/extremes_<scale>_gallery.png)

Usage:
    python analysis/figure5_extremes.py --save
    python analysis/figure5_extremes.py --seed 3 --percent 10 --save
    python analysis/figure5_extremes.py --scale zoomorphism --save
"""

import argparse
import csv
import glob
import os
import random
import sys
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.offsetbox import AnnotationBbox

sys.path.insert(0, str(Path(__file__).parent))
from robot_images import load_image_map, load_thumbnail

# ─── Paths ────────────────────────────────────────────────────────────────────

ROOT        = Path(__file__).parent.parent
ROBOTS_PATH = ROOT / "data" / "robots.csv"
IMAGES_DIR  = ROOT / "images"
PLOTS_DIR   = ROOT / "results" / "figures"

RATINGS_CONFIG = {
    "bt":  {"path": ROOT / "data" / "bt_ratings.csv",   "col_suffix": "rating", "label": "BT rating"},
    "pl":  {"path": ROOT / "data" / "pl_ratings.csv",   "col_suffix": "rating", "label": "PL rating"},
}

ADJECTIVES = {
    "anthropomorphism": "human-like",
    "zoomorphism":      "animal-like",
    "mechanomorphism":  "machine-like",
    "robomorphism":     "robot-like",
}

# Column accents: the same diverging poles as the feature figure, so "more" and
# "less" read consistently across the paper's figures. Red is always the high
# end -- here the most robot-like, there a positive effect on the score.
HIGH_COLOR = "#e34948"
LOW_COLOR  = "#2a78d6"
INK        = "#0b0b0b"
MUTED      = "#52514e"
# Score colour, set by request. It sits at 2.1:1 on white -- below the WCAG
# 4.5:1 for body text, and below the 3:1 that bold text at this size would
# need -- so the scores read as tinted rather than crisp; #c94073 is the
# nearest pink clearing 4.5:1 if legibility matters more than the hue.
SCORE_COLOR = "#ff91af"

# Per-robot thumbnail overrides, keyed on the lowercased robot name.
#   view          which view of the composite to show (0 = leftmost)
#   max_gap_frac  gutter width that separates views, as a fraction of the image
# Pleo's two views nearly touch, so the default gutter merges them into one
# thumbnail; a tighter threshold splits them and view 1 is the side profile.
VIEW_OVERRIDES = {
    "pleo": {"view": 1, "max_gap_frac": 0.01},
}

# Dropped from the sampling pools for this figure only -- they stay in the
# analysis. Nadine is a photo-realistic android of a specific person and reads
# as a photograph of a woman rather than as a robot, which is exactly why it
# scores low but makes for a confusing exemplar.
EXCLUDE_DEFAULT = ("nadine",)

# Robots chosen by hand instead of drawn, per end. Every pinned robot must sit
# inside its pool, so the figure still shows the decile it claims to. Any
# remaining slots are sampled. Cobalt is here as the mechanical-looking case:
# it and Google Car are the only two robots in the bottom decile coded with a
# mechanical embodiment, and Cobalt reads as a service robot rather than a car.
PINNED = {
    "low":  ("Babyloid", "Pleo", "Kaspar", "Cobalt"),
    "high": (),
}

FONT_NAME  = "Atkinson Hyperlegible"
FONT_GLOBS = ("~/Library/Fonts/Atkinson*.ttf", "/Library/Fonts/Atkinson*.ttf",
              "~/.fonts/Atkinson*.ttf", "/usr/share/fonts/**/Atkinson*.ttf")


def use_legible_font(name=FONT_NAME):
    """Match the other paper figures; fall back quietly if the face is absent."""
    for pattern in FONT_GLOBS:
        for path in glob.glob(os.path.expanduser(pattern), recursive=True):
            font_manager.fontManager.addfont(path)
    if name in {f.name for f in font_manager.fontManager.ttflist}:
        plt.rcParams["font.family"] = name
        return True
    print(f"note: '{name}' is not installed; falling back to the default face.")
    return False

# ─── Load ─────────────────────────────────────────────────────────────────────

def load_ratings(path, col_suffix, min_matches, scale):
    robots = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            if int(row.get(f"{scale}_matches", 0) or 0) < min_matches:
                continue
            robots.append({"name": row["robotName"].strip(),
                           "rating": float(row[f"{scale}_{col_suffix}"])})
    return robots

# ─── Plot ─────────────────────────────────────────────────────────────────────

def plot_extremes(blocks, image_map, count, block_cols, col_in, row_in):
    """Two blocks side by side, each a block_cols-wide grid of `count` robots."""
    n_rows = -(-count // block_cols)          # ceil
    total_cols = block_cols * len(blocks)
    fig, ax = plt.subplots(figsize=(col_in * total_cols, row_in * n_rows + 0.38),
                           layout="constrained")
    ax.set_xlim(0, total_cols)
    ax.set_ylim(0, n_rows)
    ax.invert_yaxis()
    ax.set_axis_off()

    # Thumbnail box in points. Kept near-square on purpose: a box wider than it
    # is tall lets a wide subject (a tailed cushion, say) fill the cell while a
    # tall humanoid is height-limited and shrinks, so the two ends of the scale
    # stop being comparable.
    box_w_pt, box_h_pt = col_in * 0.80 * 72, row_in * 0.70 * 72

    for block_i, (heading, robots, color) in enumerate(blocks):
        x0 = block_i * block_cols
        ax.text(x0 + block_cols / 2, -0.06, heading, ha="center", va="bottom",
                fontsize=9, color=color, fontweight="bold")
        for i, robot in enumerate(robots):
            row, col = divmod(i, block_cols)
            x, y = x0 + col + 0.5, row
            image_file = image_map.get(robot["name"].lower())
            override = VIEW_OVERRIDES.get(robot["name"].lower(), {})
            thumb = (load_thumbnail(IMAGES_DIR / image_file, box_w_pt, box_h_pt,
                                    **override) if image_file else None)
            if thumb:
                ax.add_artist(AnnotationBbox(thumb, (x, y + 0.36), frameon=False))
            else:
                ax.text(x, y + 0.36, "(image\nmissing)", ha="center", va="center",
                        fontsize=7, color="#8a8880")
            # Name and score are drawn separately so the score can take its
            # own colour; the name block's line count sets where the score sits.
            name = "\n".join(textwrap.wrap(robot["name"], 13))
            ax.text(x, y + 0.72, name, ha="center", va="top",
                    fontsize=7.5, color=INK, linespacing=1.2)
            ax.text(x, y + 0.72 + 0.085 * name.count("\n") + 0.085,
                    f"{robot['rating']:.0f}", ha="center", va="top",
                    fontsize=7.5, color=SCORE_COLOR, fontweight="bold")

    # Hairline between the two blocks, so the grouping reads without a box.
    if len(blocks) == 2:
        ax.axvline(block_cols, color="#dedbd4", linewidth=0.8)
    return fig


# ─── Main ─────────────────────────────────────────────────────────────────────

def main(ratings, scale, count, percent, seed, min_matches, block_cols, col_in,
         row_in, exclude=EXCLUDE_DEFAULT, save=False):
    use_legible_font()
    config = RATINGS_CONFIG[ratings]

    robots = load_ratings(config["path"], config["col_suffix"], min_matches, scale)
    dropped = {n.strip().lower() for n in exclude if n.strip()}
    kept = [r for r in robots if r["name"].lower() not in dropped]
    missing = dropped - {r["name"].lower() for r in robots}
    if missing:
        print(f"note: --exclude named {sorted(missing)}, not found in the ratings.")
    if len(kept) < len(robots):
        print(f"Excluded {len(robots) - len(kept)}: "
              f"{', '.join(sorted(dropped - missing))}")
    robots = kept
    robots.sort(key=lambda r: r["rating"], reverse=True)
    pool_size = max(count, round(len(robots) * percent / 100))
    if len(robots) < 2 * pool_size:
        raise SystemExit(f"Only {len(robots)} eligible robots; the two "
                         f"{percent}% pools would overlap.")
    top_pool = robots[:pool_size]
    bottom_pool = robots[-pool_size:]

    def choose(pool, pinned, end):
        """Pinned robots first, remaining slots sampled from the pool."""
        by_name = {r["name"].lower(): r for r in pool}
        picked, missing = [], []
        for name in pinned[:count]:
            row = by_name.get(name.strip().lower())
            (picked if row else missing).append(row or name)
        if missing:
            raise SystemExit(
                f"PINNED['{end}'] names {missing}, which are not in the "
                f"{percent}% pool (range "
                f"[{min(r['rating'] for r in pool):.1f}, "
                f"{max(r['rating'] for r in pool):.1f}]). Pin only robots that "
                "fall inside the pool, or widen --percent.")
        rest = [r for r in pool if r not in picked]
        picked += rng.sample(rest, count - len(picked))
        return picked

    # The high block is drawn first, so pinning the low block leaves it
    # untouched for a given seed.
    rng = random.Random(seed)
    high = sorted(choose(top_pool, PINNED["high"], "high"), key=lambda r: -r["rating"])
    low = sorted(choose(bottom_pool, PINNED["low"], "low"), key=lambda r: r["rating"])

    adjective = ADJECTIVES[scale]
    # Least on the left by request. The accent colours stay bound to what they
    # mean, not to which side they land on.
    blocks = [(f"Least {adjective}", low, LOW_COLOR),
              (f"Most {adjective}", high, HIGH_COLOR)]

    print(f"{len(robots)} eligible robots ({scale}, min_matches={min_matches})")
    print(f"Sampling {count} from each {percent}% pool of {pool_size}, seed {seed}\n")
    pools = {id(high): top_pool, id(low): bottom_pool}
    for heading, group, _ in blocks:
        pool = pools[id(group)]
        print(f"{heading}  (pool [{min(r['rating'] for r in pool):.1f}, "
              f"{max(r['rating'] for r in pool):.1f}]):")
        for r in group:
            print(f"    {r['name']:<24} {r['rating']:6.1f}")

    image_map = load_image_map(ROBOTS_PATH)
    fig = plot_extremes(blocks, image_map, count, block_cols, col_in, row_in)

    if save:
        PLOTS_DIR.mkdir(parents=True, exist_ok=True)
        out = PLOTS_DIR / f"extremes_{scale}_gallery.png"
        fig.savefig(out, dpi=300, facecolor="white")
        fig.savefig(out.with_suffix(".pdf"), facecolor="white")
        print(f"\nSaved to {out} and {out.with_suffix('.pdf').name}")
    else:
        plt.show()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ratings", default="pl", choices=list(RATINGS_CONFIG),
                        help="Score to rank by (default pl, the score reported in the paper)")
    parser.add_argument("--scale", default="robomorphism", choices=list(ADJECTIVES),
                        help="Morphism scale (default robomorphism)")
    parser.add_argument("--count", type=int, default=4,
                        help="Robots sampled per end (default 4)")
    parser.add_argument("--percent", type=float, default=10,
                        help="Size of each pool as a percentage of all robots (default 10, "
                             "i.e. the top and bottom decile)")
    parser.add_argument("--seed", type=int, default=48,
                        help="Seed for the within-pool draw. The default was chosen so the "
                             "draw keeps Pleo (shown as its side view) and avoids the "
                             "photo-realistic androids, which read as photographs of people "
                             "rather than robots; any other value is an arbitrary draw")
    parser.add_argument("--block-cols", type=int, default=2,
                        help="Columns per block, so --count 4 is a 2x2 grid (default 2)")
    parser.add_argument("--min-matches", type=int, default=2,
                        help="Minimum comparisons for a robot to be eligible (default 2)")
    parser.add_argument("--col-in", type=float, default=0.85,
                        help="Width in inches per column; 4 columns x 0.85 = 3.4in (default 0.85)")
    parser.add_argument("--row-in", type=float, default=1.05,
                        help="Height in inches per row (default 1.55)")
    parser.add_argument("--exclude", default=",".join(EXCLUDE_DEFAULT),
                        help="Comma-separated robot names to drop from the sampling pools "
                             f"(default '{','.join(EXCLUDE_DEFAULT)}'; pass '' to keep all)")
    parser.add_argument("--save", action="store_true",
                        help="Save to results/figures/extremes_<scale>_gallery.png")
    args = parser.parse_args()
    main(ratings=args.ratings, scale=args.scale, count=args.count,
         percent=args.percent, seed=args.seed, min_matches=args.min_matches,
         block_cols=args.block_cols, col_in=args.col_in, row_in=args.row_in,
         exclude=args.exclude.split(","), save=args.save)
