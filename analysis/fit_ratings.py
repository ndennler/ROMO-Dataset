"""Fit one continuous score per robot per perceptual axis (Section 3.3).

Each ranking page is a full left-to-right ordering of six robots. The default
model is Plackett-Luce (Eq. 2), fit by penalized maximum likelihood with L2
weight --reg (lambda in Eq. 3). --model bt fits a Bradley-Terry model to the
implied pairwise comparisons instead. Scores are rescaled to [0, 100] per axis.

Input:   data/rankings.csv
Output:  data/pl_ratings.csv (or data/bt_ratings.csv)

Usage:
    python analysis/fit_ratings.py
    python analysis/fit_ratings.py --model bt --reg 0.5
    python analysis/fit_ratings.py --input survey/responses/rankings.csv --output my_ratings.csv
"""

import argparse
import csv
import itertools
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

# ─── Config ───────────────────────────────────────────────────────────────────

ROOT           = Path(__file__).parent.parent
RESPONSES_PATH = ROOT / "data" / "rankings.csv"
OUTPUT_PATHS   = {
    "bt": ROOT / "data" / "bt_ratings.csv",
    "pl": ROOT / "data" / "pl_ratings.csv",
}

SCALE_IDS = ["anthropomorphism", "zoomorphism", "mechanomorphism", "robomorphism"]
MAX_ROBOTS = 6

# ─── Load responses ───────────────────────────────────────────────────────────

def load_placements(path):
    """Return list of {spectrumId, robots: [(name, x), ...]} dicts."""
    pages = []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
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
                pages.append({"spectrumId": spectrum_id, "robots": robots})

    return pages

# ─── Bradley-Terry fit ─────────────────────────────────────────────────────────

def fit_bt(pages, sid, robot_idx, n_robots, reg):
    """Decompose each page into independent pairwise comparisons and fit by MLE."""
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
        return np.zeros(n_robots), 0

    pairs = np.array(pairs, dtype=float)
    i_idx = pairs[:, 0].astype(int)
    j_idx = pairs[:, 1].astype(int)
    s     = pairs[:, 2]

    def neg_log_lik_and_grad(theta):
        d = theta[i_idx] - theta[j_idx]
        p = 1.0 / (1.0 + np.exp(-d))
        eps = 1e-12
        nll = -np.sum(s * np.log(p + eps) + (1 - s) * np.log(1 - p + eps))
        nll += reg * np.sum(theta ** 2)

        diff = p - s  # d(nll)/d(d)
        grad = np.zeros(n_robots)
        np.add.at(grad, i_idx, diff)
        np.add.at(grad, j_idx, -diff)
        grad += 2 * reg * theta
        return nll, grad

    theta0 = np.zeros(n_robots)
    result = minimize(neg_log_lik_and_grad, theta0, jac=True, method="L-BFGS-B")
    if not result.success:
        print(f"  Warning: optimizer did not converge ({result.message})")
    return result.x, len(pairs)

# ─── Plackett-Luce fit ─────────────────────────────────────────────────────────

def fit_pl(pages, sid, robot_idx, n_robots, reg):
    """Use each page's full ranking as one observation and fit by MLE.

    A ranking of k items is peeled into k-1 "choose the top item from the
    remaining set" softmax events. Choice sets are bucketed by size so each
    bucket's softmax + gradient can be computed as one vectorized batch.
    """
    buckets = defaultdict(list)  # set size -> list of index arrays (winner first)
    n_events = 0
    for page in pages:
        if page["spectrumId"] != sid:
            continue
        ranking = [robot_idx[name] for name, _ in
                   sorted(page["robots"], key=lambda t: -t[1])]
        for i in range(len(ranking) - 1):
            buckets[len(ranking) - i].append(ranking[i:])
            n_events += 1

    if n_events == 0:
        return np.zeros(n_robots), 0

    bucket_mats = {size: np.array(idxs, dtype=int) for size, idxs in buckets.items()}

    def neg_log_lik_and_grad(theta):
        nll = reg * np.sum(theta ** 2)
        grad = 2 * reg * theta

        for mat in bucket_mats.values():
            t = theta[mat]                                  # (rows, size)
            m = t.max(axis=1, keepdims=True)
            exp_t = np.exp(t - m)
            z = exp_t.sum(axis=1, keepdims=True)
            log_probs0 = (t[:, :1] - m) - np.log(z)          # log P(winner)
            nll -= log_probs0.sum()

            probs = exp_t / z
            probs[:, 0] -= 1.0                               # softmax - one_hot(winner)
            np.add.at(grad, mat.ravel(), probs.ravel())

        return nll, grad

    theta0 = np.zeros(n_robots)
    result = minimize(neg_log_lik_and_grad, theta0, jac=True, method="L-BFGS-B")
    if not result.success:
        print(f"  Warning: optimizer did not converge ({result.message})")
    return result.x, n_events

# ─── Main ─────────────────────────────────────────────────────────────────────

def main(model, reg, input_path=RESPONSES_PATH, output_path=None):
    pages = load_placements(input_path)
    print(f"Loaded {len(pages)} spectrum page submission(s).")

    all_robots = sorted({name for p in pages for name, _ in p["robots"]})
    robot_idx  = {name: i for i, name in enumerate(all_robots)}
    n_robots   = len(all_robots)

    fit_fn = {"bt": fit_bt, "pl": fit_pl}[model]

    ratings = {}
    matches = {s: defaultdict(int) for s in SCALE_IDS}
    total_events = 0

    for sid in SCALE_IDS:
        for page in pages:
            if page["spectrumId"] != sid:
                continue
            for name_a, name_b in itertools.combinations((n for n, _ in page["robots"]), 2):
                matches[sid][name_a] += 1
                matches[sid][name_b] += 1

        if not any(p["spectrumId"] == sid for p in pages):
            print(f"{sid}: no rankings")
            continue
        theta, n_events = fit_fn(pages, sid, robot_idx, n_robots, reg)
        # Normalise to [0, 100] using only robots that appeared in this scale
        active = [i for name, i in robot_idx.items() if matches[sid][name] > 0]
        t_active = theta[active]
        t_min, t_max = t_active.min(), t_active.max()
        if t_max > t_min:
            ratings[sid] = 100 * (theta - t_min) / (t_max - t_min)
        else:
            ratings[sid] = np.full(n_robots, 50.0)
        total_events += n_events
        label = "comparison(s)" if model == "bt" else "ranking event(s)"
        print(f"{sid}: fit from {n_events} {label}")

    unit = "pairwise comparison(s)" if model == "bt" else "ranking event(s)"
    print(f"Processed {total_events} {unit} across {n_robots} unique robot(s).")

    output_path = output_path or OUTPUT_PATHS[model]
    with open(output_path, "w", newline="") as f:
        writer = csv.writer(f)
        header = ["robotName"]
        for sid in SCALE_IDS:
            header += [f"{sid}_rating", f"{sid}_matches"]
        writer.writerow(header)

        for name in all_robots:
            i = robot_idx[name]
            row = [name]
            for sid in SCALE_IDS:
                n = matches[sid][name]
                rating = ratings[sid][i] if n > 0 else ""
                row += [f"{rating:.1f}" if rating != "" else "", n]
            writer.writerow(row)

    model_name = "Bradley-Terry" if model == "bt" else "Plackett-Luce"
    print(f"Wrote {model_name} ratings for {n_robots} robot(s) to {output_path}")

# ─── CLI ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model",         choices=["bt", "pl"], default="pl",
                        help="bt = Bradley-Terry (pairwise), pl = Plackett-Luce (full ranking). Default pl")
    parser.add_argument("--reg",           type=float, default=1.0,   help="L2 regularization strength on theta (default 1.0)")
    parser.add_argument("--input",         type=Path, default=RESPONSES_PATH, help="rankings to fit (default data/rankings.csv)")
    parser.add_argument("--output",        type=Path, help="where to save the scores (default data/pl_ratings.csv)")
    args = parser.parse_args()
    main(args.model, args.reg, args.input, args.output)
