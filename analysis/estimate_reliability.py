"""Split-half reliability of each perceptual axis (Section 4.1, Table 1).

Participants are repeatedly split into two random halves, scores are fit to
each half independently, and the two sets of scores are correlated. The
Spearman-Brown formula, 2r / (1 + r), projects that to the full sample.
Intervals are the 2.5-97.5 percentiles over splits.

The splits depend on the order of participant IDs, which were randomized for
release, so values can differ from Table 1 in the third decimal.

Input:   data/rankings.csv
Output:  results/reliability_<model>.csv, results/figures/reliability.png

Usage:
    python analysis/estimate_reliability.py --save
"""

import argparse
import csv
import itertools
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy import stats
from scipy.optimize import minimize

# ─── Paths ────────────────────────────────────────────────────────────────────

ROOT           = Path(__file__).parent.parent
RESPONSES_PATH = ROOT / "data" / "rankings.csv"
OUT_PATH       = ROOT / "results" / "figures" / "reliability.png"

SCALE_IDS  = ["anthropomorphism", "zoomorphism", "mechanomorphism", "robomorphism"]
MAX_ROBOTS = 6

# ─── Load ─────────────────────────────────────────────────────────────────────

def load_pages(path):
    """Return list of {uid, spectrumId, robots: [(name, x), ...]} across all scales."""
    pages = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            spectrum_id = row.get("spectrumID", "").strip()
            if spectrum_id not in SCALE_IDS:
                continue
            robots = []
            for i in range(1, MAX_ROBOTS + 1):
                name = row.get(f"Robot{i}Name", "").strip()
                x_raw = row.get(f"Robot{i}X", "").strip()
                if name and x_raw:
                    try:
                        robots.append((name, float(x_raw)))
                    except ValueError:
                        pass

            if len(robots) >= 2:
                pages.append({"uid": row["participant_id"], "spectrumId": spectrum_id, "robots": robots})

    return pages

def count_matches(pages, sid, robot_idx, n_robots):
    """Per-robot pairwise-comparison count for this scale (model-agnostic)."""
    matches = np.zeros(n_robots, dtype=int)
    for page in pages:
        if page["spectrumId"] != sid:
            continue
        for (name_a, _), (name_b, _) in itertools.combinations(page["robots"], 2):
            matches[robot_idx[name_a]] += 1
            matches[robot_idx[name_b]] += 1
    return matches

# ─── Fitting: bt, pl ───────────────────────────────────────────────────────

def fit_bt(pages, sid, robot_idx, n_robots, reg):
    pairs = []
    for page in pages:
        if page["spectrumId"] != sid:
            continue
        for (name_a, x_a), (name_b, x_b) in itertools.combinations(page["robots"], 2):
            if x_a == x_b:
                score_a = 0.5
            elif x_a > x_b:
                score_a = 1.0
            else:
                score_a = 0.0
            pairs.append((robot_idx[name_a], robot_idx[name_b], score_a))

    if not pairs:
        return np.zeros(n_robots)

    arr = np.array(pairs, dtype=float)
    i_idx, j_idx, s = arr[:, 0].astype(int), arr[:, 1].astype(int), arr[:, 2]

    def neg_log_lik_and_grad(theta):
        d = theta[i_idx] - theta[j_idx]
        p = 1.0 / (1.0 + np.exp(-d))
        eps = 1e-12
        nll = -np.sum(s * np.log(p + eps) + (1 - s) * np.log(1 - p + eps)) + reg * np.sum(theta ** 2)
        diff = p - s
        grad = np.zeros(n_robots)
        np.add.at(grad, i_idx, diff)
        np.add.at(grad, j_idx, -diff)
        grad += 2 * reg * theta
        return nll, grad

    result = minimize(neg_log_lik_and_grad, np.zeros(n_robots), jac=True, method="L-BFGS-B")
    return result.x

def fit_pl(pages, sid, robot_idx, n_robots, reg):
    buckets = defaultdict(list)
    for page in pages:
        if page["spectrumId"] != sid:
            continue
        ranking = [robot_idx[name] for name, _ in sorted(page["robots"], key=lambda t: -t[1])]
        for i in range(len(ranking) - 1):
            buckets[len(ranking) - i].append(ranking[i:])

    if not buckets:
        return np.zeros(n_robots)

    bucket_mats = {size: np.array(idxs, dtype=int) for size, idxs in buckets.items()}

    def neg_log_lik_and_grad(theta):
        nll = reg * np.sum(theta ** 2)
        grad = 2 * reg * theta
        for mat in bucket_mats.values():
            t = theta[mat]
            m = t.max(axis=1, keepdims=True)
            exp_t = np.exp(t - m)
            z = exp_t.sum(axis=1, keepdims=True)
            log_probs0 = (t[:, :1] - m) - np.log(z)
            nll -= log_probs0.sum()
            probs = exp_t / z
            probs[:, 0] -= 1.0
            np.add.at(grad, mat.ravel(), probs.ravel())
        return nll, grad

    result = minimize(neg_log_lik_and_grad, np.zeros(n_robots), jac=True, method="L-BFGS-B")
    return result.x

# ─── Main ─────────────────────────────────────────────────────────────────────

def main(model, n_splits, split_ratio, min_matches, reg, seed, save):
    rng = np.random.default_rng(seed)

    pages = load_pages(RESPONSES_PATH)
    uids = sorted({p["uid"] for p in pages})
    all_robots = sorted({name for p in pages for name, _ in p["robots"]})
    robot_idx = {name: i for i, name in enumerate(all_robots)}
    n_robots = len(all_robots)
    print(f"Loaded {len(pages)} page(s) from {len(uids)} participant(s), {n_robots} unique robot(s).\n")

    fit_fn = {
        "bt":  lambda pgs, sid: fit_bt(pgs, sid, robot_idx, n_robots, reg),
        "pl":  lambda pgs, sid: fit_pl(pgs, sid, robot_idx, n_robots, reg),
    }[model]

    split_size_a = int(round(len(uids) * split_ratio))
    results = {sid: {"pearson": [], "spearman": [], "n_focus": []} for sid in SCALE_IDS}

    for _ in range(n_splits):
        shuffled = rng.permutation(uids)
        uids_a = set(shuffled[:split_size_a])
        uids_b = set(shuffled[split_size_a:])
        pages_a = [p for p in pages if p["uid"] in uids_a]
        pages_b = [p for p in pages if p["uid"] in uids_b]

        for sid in SCALE_IDS:
            matches_a = count_matches(pages_a, sid, robot_idx, n_robots)
            matches_b = count_matches(pages_b, sid, robot_idx, n_robots)
            focus = np.where((matches_a >= min_matches) & (matches_b >= min_matches))[0]
            if len(focus) < 3:
                continue

            theta_a = fit_fn(pages_a, sid)
            theta_b = fit_fn(pages_b, sid)

            pr, _ = stats.pearsonr(theta_a[focus], theta_b[focus])
            sr, _ = stats.spearmanr(theta_a[focus], theta_b[focus])
            results[sid]["pearson"].append(pr)
            results[sid]["spearman"].append(sr)
            results[sid]["n_focus"].append(len(focus))

    print(f"=== Split-half inter-rater reliability ({model}, {n_splits} splits requested, "
          f"split_ratio={split_ratio}, min_matches={min_matches}) ===")
    print("95% CI is the empirical [2.5, 97.5] percentile range across the random splits "
          "(not a parametric interval on the mean) — it reflects how much the reliability "
          "estimate itself varies depending on which participants land in which half.\n")

    csv_rows = []
    for sid in SCALE_IDS:
        rs = np.array(results[sid]["pearson"])
        rhos = np.array(results[sid]["spearman"])
        if len(rs) == 0:
            print(f"{sid}:  no valid splits at this min_matches (try lowering --min-matches)\n")
            csv_rows.append({
                "scale": sid, "model": model, "n_splits": 0, "mean_n_robots": "",
                "mean_pearson_r": "", "sd_pearson_r": "", "ci_low_pearson_r": "", "ci_high_pearson_r": "",
                "sb_pearson_r": "", "sb_ci_low_pearson_r": "", "sb_ci_high_pearson_r": "",
                "mean_spearman_rho": "", "sd_spearman_rho": "", "ci_low_spearman_rho": "", "ci_high_spearman_rho": "",
                "sb_spearman_rho": "", "sb_ci_low_spearman_rho": "", "sb_ci_high_spearman_rho": "",
            })
            continue

        mean_r, sd_r = rs.mean(), rs.std(ddof=1) if len(rs) > 1 else 0.0
        mean_rho, sd_rho = rhos.mean(), rhos.std(ddof=1) if len(rhos) > 1 else 0.0
        ci_r = np.percentile(rs, [2.5, 97.5])
        ci_rho = np.percentile(rhos, [2.5, 97.5])

        sb = lambda r: 2 * r / (1 + r)  # Spearman-Brown, monotonic so percentiles transform directly
        sb_r, sb_ci_r = sb(mean_r), sb(ci_r)
        sb_rho, sb_ci_rho = sb(mean_rho), sb(ci_rho)
        mean_n = np.mean(results[sid]["n_focus"])

        print(f"=== {sid} ===  (n splits={len(rs)}, mean n robots compared={mean_n:.1f})")
        print(f"  Pearson r:   mean={mean_r:.3f}  SD={sd_r:.3f}  95% CI=[{ci_r[0]:.3f}, {ci_r[1]:.3f}]   "
              f"SB-corrected={sb_r:.3f}  95% CI=[{sb_ci_r[0]:.3f}, {sb_ci_r[1]:.3f}]")
        print(f"  Spearman ρ:  mean={mean_rho:.3f}  SD={sd_rho:.3f}  95% CI=[{ci_rho[0]:.3f}, {ci_rho[1]:.3f}]   "
              f"SB-corrected={sb_rho:.3f}  95% CI=[{sb_ci_rho[0]:.3f}, {sb_ci_rho[1]:.3f}]\n")

        csv_rows.append({
            "scale": sid, "model": model, "n_splits": len(rs), "mean_n_robots": f"{mean_n:.1f}",
            "mean_pearson_r": f"{mean_r:.4f}", "sd_pearson_r": f"{sd_r:.4f}",
            "ci_low_pearson_r": f"{ci_r[0]:.4f}", "ci_high_pearson_r": f"{ci_r[1]:.4f}",
            "sb_pearson_r": f"{sb_r:.4f}",
            "sb_ci_low_pearson_r": f"{sb_ci_r[0]:.4f}", "sb_ci_high_pearson_r": f"{sb_ci_r[1]:.4f}",
            "mean_spearman_rho": f"{mean_rho:.4f}", "sd_spearman_rho": f"{sd_rho:.4f}",
            "ci_low_spearman_rho": f"{ci_rho[0]:.4f}", "ci_high_spearman_rho": f"{ci_rho[1]:.4f}",
            "sb_spearman_rho": f"{sb_rho:.4f}",
            "sb_ci_low_spearman_rho": f"{sb_ci_rho[0]:.4f}", "sb_ci_high_spearman_rho": f"{sb_ci_rho[1]:.4f}",
        })

    print("SB = Spearman-Brown-corrected estimate of full (double-participant) sample "
          "reliability: 2r/(1+r). This is the more representative number for how "
          "reliable your published bt/pl_ratings.csv actually is.")

    csv_out = ROOT / "results" / f"reliability_{model}.csv"
    csv_out.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
        writer.writeheader()
        writer.writerows(csv_rows)
    print(f"\nWrote {csv_out}")

    # ── Plot: distribution of split-half Pearson r per scale ──────────────────

    fig, ax = plt.subplots(figsize=(8, 5.5))
    fig.patch.set_facecolor("white")

    plot_sids = [sid for sid in SCALE_IDS if results[sid]["pearson"]]
    data = [results[sid]["pearson"] for sid in plot_sids]
    bp = ax.boxplot(data, tick_labels=[s.capitalize() for s in plot_sids],
                     patch_artist=True, showmeans=True)
    for patch in bp["boxes"]:
        patch.set_facecolor("#FF91AF")
        patch.set_alpha(0.8)
    for mean_marker in bp["means"]:
        mean_marker.set_marker("D")
        mean_marker.set_markerfacecolor("#333")
        mean_marker.set_markeredgecolor("#333")

    ax.set_ylabel("Split-half Pearson r")
    ax.set_title(f"Inter-rater reliability by scale\n(model={model}, {n_splits} random splits)",
                 fontsize=11, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()

    if save:
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(OUT_PATH, dpi=150, bbox_inches="tight")
        print(f"\nSaved to {OUT_PATH}")
    else:
        plt.show()

# ─── CLI ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model",         type=str, default="pl", choices=["bt", "pl"],
                        help="Fitting method used on each half: bt or pl (default pl)")
    parser.add_argument("--n-splits",      type=int, default=200,
                        help="Number of random participant splits (default 200; the 95%% CI is an "
                             "empirical percentile over these splits, so more splits = a smoother CI)")
    parser.add_argument("--split-ratio",   type=float, default=0.5, help="Fraction of participants in half A (default 0.5)")
    parser.add_argument("--min-matches",   type=int, default=2,
                        help="Minimum pairwise comparisons per robot in EACH half to include it in that split's comparison (default 2)")
    parser.add_argument("--reg",           type=float, default=1.0, help="L2 regularization for bt/pl fits (default 1.0)")
    parser.add_argument("--seed",          type=int, default=0, help="Random seed (default 0)")
    parser.add_argument("--save", action="store_true",
                        help="Save to results/figures/reliability.png instead of showing")
    args = parser.parse_args()
    main(model=args.model, n_splits=args.n_splits, split_ratio=args.split_ratio,
         min_matches=args.min_matches, reg=args.reg, seed=args.seed, save=args.save)
