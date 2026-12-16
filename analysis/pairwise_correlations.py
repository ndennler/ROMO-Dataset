"""Pairwise correlations between the four perceptual axes (Section 4.2, Figure 3).

Stars use Benjamini-Hochberg corrected p-values over the six pairs.

Input:   data/pl_ratings.csv (or data/bt_ratings.csv with --ratings bt)
Output:  printed table, results/figures/pairwise_correlations.{png,pdf}

Usage:
    python analysis/pairwise_correlations.py --save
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

ROOT     = Path(__file__).parent.parent
OUT_PATH = ROOT / "results" / "figures" / "pairwise_correlations.png"

RATINGS_CONFIG = {
    "bt":  {"path": ROOT / "data" / "bt_ratings.csv",   "col_suffix": "rating", "label": "BT"},
    "pl":  {"path": ROOT / "data" / "pl_ratings.csv",   "col_suffix": "rating", "label": "PL"},
}

# Internal scale ids -> the paper-facing metric names.
SCALE_IDS = ["anthropomorphism", "zoomorphism", "mechanomorphism", "robomorphism"]
LABELS    = ["Human-likeness", "Animal-likeness", "Machine-likeness", "Robot-likeness"]
# Tick labels break after the hyphen so they can be set larger without colliding.
TICK_LABELS = [l.replace("-", "-\n") for l in LABELS]

# Conventional significance markers.
def stars(p):
    return "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""

STAR_LEGEND = (r"* $p_\mathrm{corr}$ < .05    ** $p_\mathrm{corr}$ < .01"
               r"    *** $p_\mathrm{corr}$ < .001")
STAR_LEGEND_TEXT = "* p_corr < .05    ** p_corr < .01    *** p_corr < .001"

def fmt_r(r):
    """Correlation with no leading zero, per APA (r cannot exceed 1)."""
    return f"{r:+.2f}".replace("0.", ".")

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

def load_ratings(path, col_suffix, min_matches):
    """Robots with enough comparisons on *every* scale, so all pairs are computed
    over the same set."""
    robots = []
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
                robots.append(entry)
    return robots

# ─── Main ─────────────────────────────────────────────────────────────────────

def main(ratings, min_matches, save):
    if not use_atkinson_hyperlegible():
        print("Note: Atkinson Hyperlegible not found; using the matplotlib default font.\n")
    config = RATINGS_CONFIG[ratings]
    robots = load_ratings(config["path"], config["col_suffix"], min_matches)
    print(f"Robots included: {len(robots)}  (ratings = {config['label']}, min_matches = {min_matches})\n")

    data = {sid: np.array([r[sid] for r in robots]) for sid in SCALE_IDS}
    n = len(SCALE_IDS)

    # Lower triangle only: pair (i, j) with j < i.
    pearson = {}
    spearman = {}
    for i in range(n):
        for j in range(i):
            pearson[(i, j)]  = stats.pearsonr(data[SCALE_IDS[i]], data[SCALE_IDS[j]])
            spearman[(i, j)] = stats.spearmanr(data[SCALE_IDS[i]], data[SCALE_IDS[j]])

    # The matrix is a family of simultaneous tests, so the Pearson p-values are
    # FDR-corrected together before being turned into significance stars.
    keys = list(pearson)
    qvals = dict(zip(keys, fdr_correct(np.array([pearson[k][1] for k in keys]))))

    # ── Correlation table ─────────────────────────────────────────────────────

    label_w = max(len(l) for l in LABELS) + 2
    col_w   = 24
    print(f"{'':>{label_w}}" + "".join(f"{lbl:>{col_w}}" for lbl in LABELS[:-1]))
    print("-" * (label_w + col_w * (n - 1)))
    for i in range(1, n):
        row = f"{LABELS[i]:>{label_w}}"
        for j in range(n - 1):
            if j < i:
                pr, _ = pearson[(i, j)]
                sr = spearman[(i, j)].statistic
                row += f"  r={fmt_r(pr)}{stars(qvals[(i, j)]):<3} rho={fmt_r(sr)}"
            else:
                row += " " * col_w
        print(row)
    print(f"\n{STAR_LEGEND_TEXT}")
    print(f"  p_corr. = Pearson p, Benjamini-Hochberg corrected across all {len(pearson)} pairs.")

    # ── Heatmap ───────────────────────────────────────────────────────────────
    # Full 4x4 grid so every metric is named on both axes; the lower triangle
    # and the diagonal are filled, leaving only the upper half blank.

    matrix = np.ma.masked_all((n, n))
    for (i, j), (r, _) in pearson.items():
        matrix[i, j] = r
    for i in range(n):
        matrix[i, i] = 1.0

    cmap = plt.get_cmap("RdBu_r").copy()
    cmap.set_bad("white")

    fig, ax = plt.subplots(figsize=(8.4, 4.4))
    fig.patch.set_facecolor("white")

    # aspect="auto" lets the cells flatten with the figure height; with the
    # imshow default ("equal") a shorter figure would just add whitespace.
    im = ax.imshow(matrix, vmin=-1, vmax=1, cmap=cmap, aspect="auto")
    cbar = plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Pearson r", fontsize=17)
    cbar.ax.tick_params(labelsize=14)

    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    ax.set_xticklabels(TICK_LABELS, fontsize=17)
    ax.set_yticklabels(TICK_LABELS, fontsize=17)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)

    # Value centred in the cell; stars tucked into the top-right corner so the
    # numbers stay optically aligned down each column.
    for (i, j), (r, _) in pearson.items():
        color = "white" if abs(r) > 0.5 else "black"
        ax.text(j, i, fmt_r(r), ha="center", va="center", fontsize=19, color=color)
        ax.text(j + 0.45, i - 0.40, stars(qvals[(i, j)]), ha="right", va="top",
                fontsize=19, color=color)
    for i in range(n):
        ax.text(i, i, "1.00", ha="center", va="center", fontsize=19, color="white")

    fig.text(0.5, 0.98, STAR_LEGEND, ha="center", va="top", fontsize=15, color="#444")
    plt.tight_layout(rect=[0, 0, 1, 0.94])

    if save:
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        outputs = [OUT_PATH, OUT_PATH.with_suffix(".pdf")]
        for out in outputs:
            fig.savefig(out, dpi=150, bbox_inches="tight")
        print("\nSaved to " + " and ".join(str(o) for o in outputs))
    else:
        plt.show()

# ─── CLI ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ratings",     type=str, default="pl", choices=list(RATINGS_CONFIG),
                        help="Morphism score to use: pl (data/pl_ratings.csv), or bt (data/bt_ratings.csv). Default pl")
    parser.add_argument("--min-matches", type=int, default=2,
                        help="Minimum matches required per scale to include a robot (default 2)")
    parser.add_argument("--save", action="store_true",
                        help="Save to results/figures/pairwise_correlations.png instead of showing")
    args = parser.parse_args()
    main(ratings=args.ratings, min_matches=args.min_matches, save=args.save)
