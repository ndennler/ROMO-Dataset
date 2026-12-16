"""Agreement between the two feature coders (Appendix B.4).

Reports percent agreement and Cohen's kappa per feature for the independent
first pass (89.0% overall in the paper) and for the final codings made after
disagreements were reviewed (99.4%). Kappa is n/a when both raters gave every
robot the same label.

Features added in this work were double-coded for all 201 robots; features
inherited from MUFaSAA only for the 35 robots that dataset does not cover.
Within a feature's coded scope a blank cell means 0.

Inputs:  data/coding/{first_pass,final}_rater_{A,B}.csv

Usage:
    python analysis/coder_agreement.py
"""

from pathlib import Path

import pandas as pd

# ─── Paths ────────────────────────────────────────────────────────────────────

CODING_DIR = Path(__file__).parent.parent / "data" / "coding"
ID_COLS    = ("robot",)

# Features whose values are text categories rather than 0/1 counts, so a blank
# cell cannot be read as 0.
CATEGORICAL = {
    "Most Prominent Color",
    "Eye placement (up, raised, center, low, or down?)",
    "Distance between eyes (close, middle, far, opposite ends)",
}

# Eye-geometry features where Rater A's "0" and Rater B's blank both mean "no
# eyes to place". Folding them into one label keeps those rows from showing up
# as 24 spurious disagreements.
EYE_GEOMETRY = {
    "Eye placement (up, raised, center, low, or down?)",
    "Distance between eyes (close, middle, far, opposite ends)",
}
NONE_LABEL = "none"

# ─── Load ─────────────────────────────────────────────────────────────────────

def load_codings(tag):
    """Both raters' sheets for one pass ("first_pass" or "final")."""
    rater_a = pd.read_csv(CODING_DIR / f"{tag}_rater_A.csv")
    rater_b = pd.read_csv(CODING_DIR / f"{tag}_rater_B.csv")
    rater_b = rater_b.set_index("robot").loc[rater_a["robot"]].reset_index()[list(rater_a.columns)]

    features = [c for c in rater_a.columns if c not in ID_COLS]
    return rater_a, rater_b, features

# ─── Normalization ────────────────────────────────────────────────────────────

def normalize(value, categorical):
    """Cell -> comparable label, or None when the cell is empty."""
    if pd.isna(value):
        return None
    if isinstance(value, str):
        text = value.strip().lower()
        if not text:
            return None
        if categorical:
            return text
        # Numeric feature typed as text ("0", "2").
        try:
            return int(float(text))
        except ValueError:
            return text
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value

def build_pairs(rater_a, rater_b, feature):
    """[(robot, rater_a_label, rater_b_label)] over the feature's coded scope."""
    categorical = feature in CATEGORICAL
    eye_geometry = feature in EYE_GEOMETRY
    pairs = []
    for robot, fv, nv in zip(rater_a["robot"], rater_a[feature], rater_b[feature]):
        a = normalize(fv, categorical)
        b = normalize(nv, categorical)
        if a is None and b is None:
            continue  # Neither rater reviewed this robot for this feature.
        if eye_geometry:
            # Rater A's 0 and Rater B's blank both mean "no eyes"; a blank
            # opposite a real placement stays a disagreement.
            a = NONE_LABEL if a in (None, 0, "0") else a
            b = NONE_LABEL if b in (None, 0, "0") else b
        elif not categorical:
            # Blank inside the coded scope means 0.
            a = 0 if a is None else a
            b = 0 if b is None else b
        pairs.append((robot, a, b))
    return pairs

# ─── Agreement ────────────────────────────────────────────────────────────────

def cohens_kappa(pairs):
    """Cohen's kappa, or None when it is undefined (both raters constant)."""
    n = len(pairs)
    if n == 0:
        return None
    labels = sorted({a for _, a, _ in pairs} | {b for _, _, b in pairs}, key=str)
    observed = sum(1 for _, a, b in pairs if a == b) / n

    expected = 0.0
    for label in labels:
        pa = sum(1 for _, a, _ in pairs if a == label) / n
        pb = sum(1 for _, _, b in pairs if b == label) / n
        expected += pa * pb

    if abs(1.0 - expected) < 1e-12:
        return None  # No variance to correct for -- kappa is 0/0.
    return (observed - expected) / (1.0 - expected)

def positive_count(pairs, index):
    """How many robots one rater marked non-zero -- the feature's prevalence."""
    return sum(1 for p in pairs if p[index] not in (0, None, NONE_LABEL))

def summarize(rater_a, rater_b, features):
    rows = []
    for feature in features:
        pairs = build_pairs(rater_a, rater_b, feature)
        disagreements = [p for p in pairs if p[1] != p[2]]
        numeric = [p for p in disagreements
                   if isinstance(p[1], int) and isinstance(p[2], int)]
        rows.append({
            "feature": feature,
            "n": len(pairs),
            "n_disagree": len(disagreements),
            "agreement": (len(pairs) - len(disagreements)) / len(pairs) if pairs else float("nan"),
            "kappa": cohens_kappa(pairs),
            "rater_a_1": positive_count(pairs, 1),
            "rater_b_1": positive_count(pairs, 2),
            # One-sided disagreement (all f>n or all n>f) points at a definition
            # mismatch rather than per-robot noise.
            "f_higher": sum(1 for p in numeric if p[1] > p[2]),
            "n_higher": sum(1 for p in numeric if p[2] > p[1]),
            "disagreements": disagreements,
        })
    return rows

# ─── Report ───────────────────────────────────────────────────────────────────

def fmt_kappa(kappa):
    return "     n/a" if kappa is None else f"{kappa:8.3f}"

def print_summary(rows):
    print("=" * 96)
    print("PER-FEATURE AGREEMENT  (sorted by number of disagreements)")
    print("=" * 96)
    print(f"{'feature':<58}{'n':>5}{'disagree':>10}{'agree%':>9}{'kappa':>9}"
          f"{'rater_a_1':>10}{'rater_b_1':>10}{'skew':>8}")
    print("-" * 96)
    for r in sorted(rows, key=lambda r: (-r["n_disagree"], r["feature"])):
        # "skew" flags disagreements that all run one direction.
        skew = ""
        if r["n_disagree"] >= 3 and (r["f_higher"] == 0) != (r["n_higher"] == 0):
            skew = "N>F" if r["n_higher"] else "F>N"
        print(f"{r['feature']:<58}{r['n']:>5}{r['n_disagree']:>10}"
              f"{100 * r['agreement']:>8.1f}%{fmt_kappa(r['kappa'])}"
              f"{r['rater_a_1']:>10}{r['rater_b_1']:>10}{skew:>8}")
    print("-" * 96)
    total = sum(r["n"] for r in rows)
    total_d = sum(r["n_disagree"] for r in rows)
    clean = sum(1 for r in rows if r["n_disagree"] == 0)
    print(f"{'TOTAL':<58}{total:>5}{total_d:>10}{100 * (total - total_d) / total:>8.1f}%")
    print(f"\n{clean}/{len(rows)} features agree perfectly. "
          f"n/a kappa = both raters gave every robot the same single label.")
    print("rater_a_1/rater_b_1 = robots each rater marked non-zero. When both are "
          "near 0 or near n,\nkappa is unstable and a low value may be a base-rate "
          "artifact rather than real disagreement.\n"
          "skew = every disagreement runs one direction, which suggests the two "
          "raters applied\ndifferent definitions rather than differing robot by robot.")


if __name__ == "__main__":
    for tag in ("first_pass", "final"):
        rater_a, rater_b, features = load_codings(tag)
        print(f"\n{tag}: {len(rater_a)} robots x {len(features)} features")
        print_summary(summarize(rater_a, rater_b, features))
