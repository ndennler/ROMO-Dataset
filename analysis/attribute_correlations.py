"""Correlations between perceptual axes and robot attributes (Section 4.3, Figure 4).

Attributes are per-robot means: MUFaSAA's published ratings for 166 robots and
our perception study for the other 35. Stars use Benjamini-Hochberg corrected
p-values over all 40 cells.

--as-published reproduces the figure printed in the paper. That figure was made
before a naming error was fixed: the robot Handle was recorded as "Hexa", which
collided with a different robot, HEXA, once names were lowercased. Handle was
dropped and HEXA was paired with Handle's scores (n = 200). The default uses
the corrected data (n = 201).

Inputs:  data/pl_ratings.csv (or data/bt_ratings.csv), data/combined/RobotAverages.csv
Output:  printed tables, results/figures/attribute_correlations.{png,pdf}

Usage:
    python analysis/attribute_correlations.py --save
    python analysis/attribute_correlations.py --as-published --save
"""

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from scipy import stats

# ─── Fonts ────────────────────────────────────────────────────────────────────

FONT_DIRS = [
    Path.home() / "Library" / "Fonts",           # macOS, per-user
    Path("/Library/Fonts"),                      # macOS, system-wide
    Path.home() / ".local" / "share" / "fonts",  # Linux, per-user
    Path("/usr/share/fonts"),                    # Linux, system-wide
]

def use_atkinson_hyperlegible():
    """Make Atkinson Hyperlegible the default font, if it is installed.

    matplotlib maintains its own font cache and does not reliably pick up
    user-installed fonts, so the files are registered by path rather than by
    family name. Returns False (leaving the matplotlib default in place) when
    the font is not found, so the script still runs on a machine without it.
    """
    # Type 42 embeds the font in the PDF as TrueType; matplotlib's Type 3
    # default is rejected by most publishers' camera-ready checks.
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["ps.fonttype"] = 42

    found = False
    for directory in FONT_DIRS:
        if not directory.exists():
            continue
        for path in sorted(directory.glob("AtkinsonHyperlegible*.[to]tf")):
            font_manager.fontManager.addfont(str(path))
            found = True
    if found:
        plt.rcParams["font.family"] = "Atkinson Hyperlegible"
        # Point mathtext at the same family so the $p_corr$ subscript matches the
        # surrounding text instead of falling back to matplotlib's DejaVu math font.
        plt.rcParams["mathtext.fontset"] = "custom"
        plt.rcParams["mathtext.rm"] = "Atkinson Hyperlegible"
        plt.rcParams["mathtext.it"] = "Atkinson Hyperlegible:italic"
        plt.rcParams["mathtext.bf"] = "Atkinson Hyperlegible:bold"
    return found

# ─── Paths ────────────────────────────────────────────────────────────────────

ROOT      = Path(__file__).parent.parent
MUF_PATH  = ROOT / "data" / "combined" / "RobotAverages.csv"
OUT_PATH  = ROOT / "results" / "figures" / "attribute_correlations.png"

RATINGS_CONFIG = {
    "bt":  {"path": ROOT / "data" / "bt_ratings.csv",   "col_suffix": "rating", "label": "BT"},
    "pl":  {"path": ROOT / "data" / "pl_ratings.csv",   "col_suffix": "rating", "label": "PL"},
}

# Internal scale ids -> the paper-facing metric names.
SCALE_IDS    = ["anthropomorphism", "zoomorphism", "mechanomorphism", "robomorphism"]
SCALE_LABELS = ["Human-likeness", "Animal-likeness", "Machine-likeness", "Robot-likeness"]

# Display label -> column in data/combined/RobotAverages.csv. Ambiguity, atypicality, and
# identity closeness are intentionally left out.
MUF_COLS = {
    "Warmth":                 "AVERAGE WARMTH RATING",
    "Competence":             "AVERAGE COMPETENCE RATING",
    "Discomfort":             "AVERAGE DISCOMFORT RATING",
    "Perception":             "AVERAGE PERCEPTION AND INTERPRETATION RATING",
    "Tactile Interaction":    "AVERAGE TACTILE INTERACTION AND MOBILITY RATING",
    "Nonverbal Interaction":  "AVERAGE NONVERBAL INTERACTION RATING",
    "Masculine":              "AVERAGE MASCULINE RATING",
    "Feminine":               "AVERAGE FEMININE RATING",
    "Likeability":            "AVERAGE LIKEABILITY RATING",
    "Social Role":            "AVERAGE SOCIAL ROLE RATING",
}

STAR_LEGEND = (r"* $p_\mathrm{corr}$ < .05    ** $p_\mathrm{corr}$ < .01"
               r"    *** $p_\mathrm{corr}$ < .001")
STAR_LEGEND_TEXT = "* p_corr < .05    ** p_corr < .01    *** p_corr < .001"

def stars(q):
    return "***" if q < 0.001 else "**" if q < 0.01 else "*" if q < 0.05 else ""

def fmt_r(r):
    """Correlation with no leading zero, per APA (r cannot exceed 1)."""
    return f"{r:+.2f}".replace("0.", ".")

def wrap(label):
    """Break multi-word labels across lines so they fit a heatmap cell."""
    return label.replace(" ", "\n").replace("-", "-\n")

def fdr_correct(pvals):
    """Benjamini-Hochberg step-up FDR correction. Same implementation as
    analyze_metaphor_effects.py, kept identical for comparability."""
    n = len(pvals)
    order = np.argsort(pvals)
    corrected = np.empty(n)
    cummin = np.inf
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        corrected[i] = min(cummin, pvals[i] * n / (rank + 1))
        cummin = corrected[i]
    return np.clip(corrected, 0, 1)

# ─── Load ─────────────────────────────────────────────────────────────────────

def load_morphism_ratings(path, col_suffix, min_matches):
    data = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            entry = {"name": row["robotName"]}
            skip = False
            for sid in SCALE_IDS:
                m = int(row.get(f"{sid}_matches", 0) or 0)
                if m < min_matches:
                    skip = True
                    break
                entry[sid] = float(row[f"{sid}_{col_suffix}"])
            if not skip:
                data[row["robotName"].lower().strip()] = entry
    return data

def load_mufasaa(path):
    data = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            entry = {"name": row["Robot"]}
            for key, col in MUF_COLS.items():
                val = row.get(col, "").strip()
                entry[key] = float(val) if val else None
            data[row["Robot"].lower().strip()] = entry
    return data

# ─── Main ─────────────────────────────────────────────────────────────────────

def main(ratings, min_matches, save, scale=None, as_published=False):
    if not use_atkinson_hyperlegible():
        print("Note: Atkinson Hyperlegible not found; using the matplotlib default font.\n")

    config = RATINGS_CONFIG[ratings]
    rating_data = load_morphism_ratings(config["path"], config["col_suffix"], min_matches)
    out_path = OUT_PATH
    if as_published:
        # Reproduce the name collision behind the printed Figure 4.
        rating_data["hexa"] = rating_data.pop("handle")
        out_path = OUT_PATH.with_stem(OUT_PATH.stem + "_as_published")
    muf_data = load_mufasaa(MUF_PATH)

    scales = [scale] if scale else SCALE_IDS
    labels = [SCALE_LABELS[SCALE_IDS.index(s)] for s in scales]
    muf_keys = list(MUF_COLS)

    # Match on lowercased name
    matched = []
    for key, rating in rating_data.items():
        if key in muf_data:
            muf = muf_data[key]
            if all(muf[k] is not None for k in muf_keys):
                matched.append({**rating, **{k: muf[k] for k in muf_keys}})

    print(f"Matched robots: {len(matched)}  (ratings = {config['label']}, "
          f"min_matches per scale = {min_matches}, source = {MUF_PATH.name})\n")

    # ── Correlations, FDR-corrected across the whole metric x rating family ────

    results = {}
    for sid in scales:
        scores = np.array([r[sid] for r in matched])
        results[sid] = {}
        for mk in muf_keys:
            vals = np.array([r[mk] for r in matched])
            pr, pp = stats.pearsonr(scores, vals)
            sr, sp = stats.spearmanr(scores, vals)
            results[sid][mk] = {"r": pr, "p": pp, "rho": sr, "rho_p": sp}

    cells = [(sid, mk) for sid in scales for mk in muf_keys]
    qvals = fdr_correct(np.array([results[sid][mk]["p"] for sid, mk in cells]))
    for (sid, mk), q in zip(cells, qvals):
        results[sid][mk]["q"] = q

    # ── Printed tables (one per metric, sorted by |Pearson r|) ────────────────

    for sid, lbl in zip(scales, labels):
        print(f"=== {lbl} vs. MUFaSAA ratings ===")
        print(f"{'rating':>24}   {'Pearson r':>10}   {'p_corr.':>8}   {'Spearman rho':>12}")
        for mk in sorted(muf_keys, key=lambda k: -abs(results[sid][k]["r"])):
            res = results[sid][mk]
            print(f"{mk:>24}   {fmt_r(res['r']):>9}{stars(res['q']):<3}   {res['q']:>8.3f}   {res['rho']:>+12.2f}")
        print()
    print(f"\n{STAR_LEGEND_TEXT}")
    print(f"  p_corr. = Pearson p, Benjamini-Hochberg corrected across all {len(cells)} cells.")

    # ── Heatmap: metrics x MUFaSAA ratings, colored by Pearson r ──────────────

    n_rows, n_cols = len(scales), len(muf_keys)
    matrix = np.array([[results[sid][mk]["r"] for mk in muf_keys] for sid in scales])

    fig, ax = plt.subplots(figsize=(1.5 * n_cols + 3.0, 0.85 * n_rows + 2.2))
    fig.patch.set_facecolor("white")

    im = ax.imshow(matrix, vmin=-1, vmax=1, cmap="RdBu_r", aspect="auto")
    cbar = plt.colorbar(im, ax=ax, fraction=0.02, pad=0.02)
    cbar.set_label("Pearson r", fontsize=21)
    cbar.ax.tick_params(labelsize=17)

    ax.set_xticks(range(n_cols))
    ax.set_yticks(range(n_rows))
    ax.set_xticklabels([wrap(k) for k in muf_keys], fontsize=19)
    ax.set_yticklabels([wrap(l) for l in labels], fontsize=20)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)

    for i, sid in enumerate(scales):
        for j, mk in enumerate(muf_keys):
            res = results[sid][mk]
            color = "white" if abs(res["r"]) > 0.5 else "black"
            ax.text(j, i, fmt_r(res["r"]), ha="center", va="center", fontsize=23, color=color)
            ax.text(j + 0.45, i - 0.38, stars(res["q"]), ha="right", va="top",
                    fontsize=23, color=color)

    fig.text(0.5, 0.98, STAR_LEGEND, ha="center", va="top", fontsize=19, color="#444")
    plt.tight_layout(rect=[0, 0, 1, 0.94])

    if save:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        outputs = [out_path, out_path.with_suffix(".pdf")]
        for out in outputs:
            fig.savefig(out, dpi=150, bbox_inches="tight")
        print("\nSaved to " + " and ".join(str(o) for o in outputs))
    else:
        plt.show()

# ─── CLI ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ratings",     type=str, default="pl", choices=list(RATINGS_CONFIG),
                        help="Morphism score to compare: pl (data/pl_ratings.csv), bt "
                             "(data/bt_ratings.csv). Default pl")
    parser.add_argument("--scale",       type=str, default=None, choices=SCALE_IDS,
                        help="Show only one morphism metric (default: all four)")
    parser.add_argument("--min-matches", type=int, default=2,
                        help="Minimum matches required per scale to include a robot (default 2)")
    parser.add_argument("--save", action="store_true",
                        help="Save to results/figures/attribute_correlations.png instead of showing")
    parser.add_argument("--as-published", action="store_true",
                        help="Reproduce the printed figure, including its Handle/HEXA name collision")
    args = parser.parse_args()
    main(ratings=args.ratings, min_matches=args.min_matches, save=args.save, scale=args.scale, as_published=args.as_published)
