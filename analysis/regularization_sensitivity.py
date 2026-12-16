"""Sensitivity of the scores to the regularization weight (Appendix B.2, Figure 8).

Refits the model across a range of lambda and compares each fit with lambda = 1,
the value used in the paper: rank correlations, rank shifts, score shifts, and
how many of the top ten robots are retained.

Input:   data/rankings.csv
Outputs: results/pl_reg_sensitivity.md, results/figures/pl_reg_sensitivity.{png,pdf}

Usage:
    python analysis/regularization_sensitivity.py --save
"""

import argparse
import glob
import importlib.util
import os
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from scipy import stats

# ─── Paths ────────────────────────────────────────────────────────────────────

ROOT      = Path(__file__).parent.parent
FIT_PATH  = Path(__file__).parent / "fit_ratings.py"
OUT_PNG   = ROOT / "results" / "figures" / "pl_reg_sensitivity.png"
OUT_MD    = ROOT / "results" / "pl_reg_sensitivity.md"

REFERENCE_REG = 1.0      # the value fit_ratings.py uses by default
RHO_FLOOR = 0.90         # y-axis floor for the correlation panel

# Which shift statistic the lower panel plots. "mean_shift" is the typical
# robot's positional movement; "max_shift" is a single-robot worst case out of
# 201 and steps around as the argmax changes, which reads as structure that
# is not there.
#
# Deliberately NOT a rating-based metric: the per-scale rescale to [0, 100]
# means a rating difference absorbs changes in the scale's spread, and it
# inverts the comparison -- at lambda = 0.01 the mean rating difference (5.64)
# looks worse than at lambda = 10 (2.51) even though the ranking moves less
# than half as far. Linearly matching the fits shows ~70% of that difference
# is scale compression rather than reordering.
# "score_shift" is mean |change| in the 0-100 score the paper reports, which
# is what the feature analysis's effect sizes are denominated in. It is the
# better companion to the rho panel above: rho already answers whether the
# ordering moves, so spending the second panel on the reported magnitude says
# something new rather than restating the same thing in other units.
#
# Alternatives: "mean_shift"/"max_shift" (rank positions), or "score_resid"
# (score movement with the pure scale change divided out).
SHIFT_METRIC = "score_shift"
SHIFT_LABEL = "mean score shift"

SCALE_LABELS = {
    "anthropomorphism": "Human-like",
    "zoomorphism":      "Animal-like",
    "mechanomorphism":  "Machine-like",
    "robomorphism":     "Robot-like",
}

# Categorical slots 1, 2, 3, 7 of the reference palette. Slot 4 (yellow) was
# rejected: against orange it measures dE 13.7 for normal vision, below the 15
# floor. This set validates all-pairs (worst CVD dE 9.2, normal dE 16.3).
SERIES_COLORS = {
    "anthropomorphism": "#2a78d6",
    "zoomorphism":      "#eb6834",
    "mechanomorphism":  "#1baf7a",
    "robomorphism":     "#4a3aa7",
}

COLUMN_WIDTH_IN = 3.4
FONT_NAME  = "Atkinson Hyperlegible"
FONT_GLOBS = ("~/Library/Fonts/Atkinson*.ttf", "/Library/Fonts/Atkinson*.ttf",
              "~/.fonts/Atkinson*.ttf", "/usr/share/fonts/**/Atkinson*.ttf")


def use_legible_font(name=FONT_NAME):
    for pattern in FONT_GLOBS:
        for path in glob.glob(os.path.expanduser(pattern), recursive=True):
            font_manager.fontManager.addfont(path)
    if name in {f.name for f in font_manager.fontManager.ttflist}:
        plt.rcParams["font.family"] = name
        return True
    print(f"note: '{name}' is not installed; falling back to the default face.")
    return False


def load_fitter():
    """Import fit_ratings as a module so the fit runs in memory."""
    spec = importlib.util.spec_from_file_location("fit_ratings", FIT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

# ─── Fit ──────────────────────────────────────────────────────────────────────

def fit_all_scales(fitter, pages, robot_idx, n_robots, matches, reg, model):
    """{scale: ratings array} for one regularization strength.

    Mirrors fit_ratings.main's rescaling exactly -- [0, 100] over the robots
    that appeared in that scale -- so the numbers are comparable to the shipped
    ratings files.
    """
    fit_fn = {"bt": fitter.fit_bt, "pl": fitter.fit_pl}[model]
    out = {}
    for sid in fitter.SCALE_IDS:
        theta, _ = fit_fn(pages, sid, robot_idx, n_robots, reg)
        active = [i for name, i in robot_idx.items() if matches[sid][name] > 0]
        t_active = theta[active]
        lo, hi = t_active.min(), t_active.max()
        out[sid] = (100 * (theta - lo) / (hi - lo) if hi > lo
                    else np.full(n_robots, 50.0))
    return out


def count_matches(fitter, pages):
    import itertools
    matches = {s: defaultdict(int) for s in fitter.SCALE_IDS}
    for page in pages:
        sid = page["spectrumId"]
        for a, b in itertools.combinations((n for n, _ in page["robots"]), 2):
            matches[sid][a] += 1
            matches[sid][b] += 1
    return matches

# ─── Compare ──────────────────────────────────────────────────────────────────

def compare(reference, candidate):
    """Rank-stability metrics for one scale at one lambda, vs the reference."""
    # Rank 1 = highest rated, so negate before ranking.
    ref_rank = stats.rankdata(-reference)
    cand_rank = stats.rankdata(-candidate)
    shift = np.abs(ref_rank - cand_rank)
    top_ref = set(np.argsort(-reference)[:10])
    top_cand = set(np.argsort(-candidate)[:10])
    # Score movement, in points on the 0-100 scale the paper reports. Part of
    # it is the scale compressing rather than robots reordering, so the
    # residual after linearly matching the candidate onto the reference is
    # carried alongside: that is the part attributable to reordering alone.
    score_shift = float(np.abs(reference - candidate).mean())
    slope, intercept = np.polyfit(candidate, reference, 1)
    score_resid = float(np.abs(reference - (slope * candidate + intercept)).mean())
    return {
        "rho": stats.spearmanr(reference, candidate).statistic,
        "tau": stats.kendalltau(reference, candidate).statistic,
        "max_shift": float(shift.max()),
        "mean_shift": float(shift.mean()),
        "score_shift": score_shift,
        "score_resid": score_resid,
        "top10": len(top_ref & top_cand),
        "spread": float(np.std(candidate)),
    }

# ─── Report ───────────────────────────────────────────────────────────────────

def print_report(regs, results, fitter, n_active):
    for sid in fitter.SCALE_IDS:
        print(f"\n{SCALE_LABELS[sid]} ({sid}, {n_active[sid]} robots)")
        print(f"  {'lambda':>8} {'rho':>7} {'tau':>7} {'maxrk':>5} {'meanrk':>6} "
              f"{'score':>6} {'resid':>6} {'top10':>6} {'spread':>7}")
        for reg in regs:
            m = results[sid][reg]
            mark = "  <- reference" if reg == REFERENCE_REG else ""
            print(f"  {reg:8.3g} {m['rho']:7.4f} {m['tau']:7.4f} "
                  f"{m['max_shift']:5.0f} {m['mean_shift']:6.2f} "
                  f"{m['score_shift']:6.2f} {m['score_resid']:6.2f} "
                  f"{m['top10']:5d}/10 {m['spread']:7.2f}{mark}")


def write_md(regs, results, fitter, n_active, model, path=OUT_MD):
    lines = [f"# Plackett-Luce regularization sensitivity",
             "",
             f"Rank stability of the `{model}` fit as the L2 penalty (`--reg`) sweeps",
             f"from {min(regs):g} to {max(regs):g}, measured against the "
             f"$\\lambda = {REFERENCE_REG:g}$ fit that",
             "`fit_ratings.py` uses by default and the paper reports.",
             "",
             "`rho`/`tau` are rank correlations against the reference. `max rank`/",
             "`mean rank` are the largest and average change in a robot's rank",
             "position. `mean score` is the average absolute change in the 0-100",
             "score, the units the paper reports; part of it is the scale",
             "compressing rather than robots reordering, so `score (rescaled out)`",
             "gives the residual once each fit is linearly matched onto the",
             "reference. `top-10` is how many of the reference top ten survive;",
             "`spread` is the SD of the rescaled ratings.",
             "",
             "Regenerate with `python analysis/regularization_sensitivity.py --save`.",
             ""]
    for sid in fitter.SCALE_IDS:
        lines += [f"## {SCALE_LABELS[sid]} ({n_active[sid]} robots)", "",
                  "| lambda | rho | tau | max rank | mean rank | mean score | "
                  "score (rescaled out) | top-10 | spread |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for reg in regs:
            m = results[sid][reg]
            ref = " **(reference)**" if reg == REFERENCE_REG else ""
            lines.append(f"| {reg:g}{ref} | {m['rho']:.4f} | {m['tau']:.4f} | "
                         f"{m['max_shift']:.0f} | {m['mean_shift']:.2f} | "
                         f"{m['score_shift']:.2f} | {m['score_resid']:.2f} | "
                         f"{m['top10']}/10 | {m['spread']:.2f} |")
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines))
    return path


def plot(regs, results, fitter, save):
    use_legible_font()
    fig, (ax_rho, ax_shift) = plt.subplots(
        2, 1, figsize=(COLUMN_WIDTH_IN, 4.15), layout="constrained", sharex=True)
    fig.get_layout_engine().set(h_pad=0.03, w_pad=0.01, hspace=0.06)
    fig.patch.set_facecolor("white")

    for sid in fitter.SCALE_IDS:
        color = SERIES_COLORS[sid]
        rho = [results[sid][r]["rho"] for r in regs]
        shift = [results[sid][r][SHIFT_METRIC] for r in regs]
        for ax, series in ((ax_rho, rho), (ax_shift, shift)):
            ax.plot(regs, series, color=color, linewidth=1.6,
                    marker="o", markersize=2.6, label=SCALE_LABELS[sid])

    for ax in (ax_rho, ax_shift):
        ax.set_xscale("log")
        ax.set_facecolor("white")
        ax.grid(True, color="#e8e6e1", linewidth=0.5)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color("#c9c7c1")
        ax.tick_params(labelsize=7.5, length=2, color="#c9c7c1")
        # The reference fit: rho is 1 and shift is 0 there by construction.
        ax.axvline(REFERENCE_REG, color="#8a8880", linewidth=0.7, zorder=0)

    # Fixed floor at 0.9 rather than autoscaling: on an auto axis the whole
    # sweep spans 0.983-1.000 and the curves look dramatic, when the point is
    # that every value is near-perfectly correlated with the reference fit.
    ax_rho.set_ylim(RHO_FLOOR, 1.005)
    ax_rho.set_yticks(np.arange(RHO_FLOOR, 1.001, 0.02))
    ax_rho.set_ylabel("Spearman $\\rho$ vs $\\lambda=1$", fontsize=8)
    ax_shift.set_ylabel(SHIFT_LABEL, fontsize=8)
    ax_shift.set_xlabel("L2 regularization $\\lambda$", fontsize=8.5)
    # Four series, so a legend is required and direct labels are too crowded on
    # a 3.4in panel. One figure-level legend above both panels, in a single row
    # of four, rather than one inside a panel where it overlaps the curves.
    handles, labels = ax_rho.get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside upper center", ncol=4,
               fontsize=7, frameon=False, handlelength=1.1,
               handletextpad=0.4, columnspacing=1.0)

    if save:
        OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(OUT_PNG, dpi=300, facecolor="white")
        fig.savefig(OUT_PNG.with_suffix(".pdf"), facecolor="white")
        print(f"\nSaved {OUT_PNG} and {OUT_PNG.with_suffix('.pdf').name}")
    else:
        plt.show()

# ─── Main ─────────────────────────────────────────────────────────────────────

def main(model, low, high, points, save):
    fitter = load_fitter()
    pages = fitter.load_placements(fitter.RESPONSES_PATH)
    all_robots = sorted({n for p in pages for n, _ in p["robots"]})
    robot_idx = {n: i for i, n in enumerate(all_robots)}
    matches = count_matches(fitter, pages)
    n_active = {sid: sum(1 for n in all_robots if matches[sid][n] > 0)
                for sid in fitter.SCALE_IDS}

    regs = sorted(set(np.logspace(np.log10(low), np.log10(high), points))
                  | {REFERENCE_REG})
    print(f"{len(pages)} pages, {len(all_robots)} robots, model={model}")
    print(f"sweeping lambda over {len(regs)} values from {min(regs):g} to {max(regs):g}")

    fits = {}
    for reg in regs:
        fits[reg] = fit_all_scales(fitter, pages, robot_idx, len(all_robots),
                                   matches, reg, model)

    # Compare only over robots that actually appeared in a given scale.
    results = {sid: {} for sid in fitter.SCALE_IDS}
    for sid in fitter.SCALE_IDS:
        active = [i for n, i in robot_idx.items() if matches[sid][n] > 0]
        reference = fits[REFERENCE_REG][sid][active]
        for reg in regs:
            results[sid][reg] = compare(reference, fits[reg][sid][active])

    print_report(regs, results, fitter, n_active)
    md = write_md(regs, results, fitter, n_active, model)
    print(f"\nWrote {md}")
    plot(regs, results, fitter, save)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="pl", choices=["pl", "bt"],
                        help="Which fit to sweep (default pl)")
    parser.add_argument("--low", type=float, default=0.01,
                        help="Smallest lambda (default 0.01)")
    parser.add_argument("--high", type=float, default=100.0,
                        help="Largest lambda (default 100)")
    parser.add_argument("--points", type=int, default=21,
                        help="Number of lambda values, log-spaced (default 21)")
    parser.add_argument("--save", action="store_true",
                        help="Save the figure to results/figures/")
    args = parser.parse_args()
    main(model=args.model, low=args.low, high=args.high, points=args.points, save=args.save)
