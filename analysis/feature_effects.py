"""Design features associated with robot-likeness (Section 4.4, Figure 6, Tables 2-4).

Binary features use Welch's t-test, counts and continuous features Spearman's
rho, and categorical features Kruskal-Wallis. P-values are Benjamini-Hochberg
corrected over all tested features.

Inputs:  data/pl_ratings.csv (or data/bt_ratings.csv), data/combined/RobotDescriptors.csv,
         data/coding/final_rater_{A,B}.csv (for Cohen's kappa)
Outputs: printed table, results/figures/robomorphism_features.{png,pdf},
         results/robomorphism_features_table.md (LaTeX for Tables 2-4)

Usage:
    python analysis/feature_effects.py --save
"""

import argparse
import csv
import glob
import os
import re
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
from scipy import stats

from coder_agreement import build_pairs, cohens_kappa, load_codings

# ─── Paths ────────────────────────────────────────────────────────────────────

ROOT      = Path(__file__).parent.parent
DESC_PATH = ROOT / "data" / "combined" / "RobotDescriptors.csv"
OUT_PATH  = ROOT / "results" / "figures" / "robomorphism_features.png"
TABLE_PATH = ROOT / "results" / "robomorphism_features_table.md"

# Final codings from both raters, for Cohen's kappa. These were recorded after
# disagreements had been discussed and both raters revised their sheets, so this
# is not first-pass agreement (see coder_agreement.py for both).

RATINGS_CONFIG = {
    "bt":  {"path": ROOT / "data" / "bt_ratings.csv",   "col_suffix": "rating", "label": "BT rating"},
    "pl":  {"path": ROOT / "data" / "pl_ratings.csv",   "col_suffix": "rating", "label": "PL rating"},
}

# ─── Figure style (single-column) ────────────────────────────────────────────

COLUMN_WIDTH_IN = 3.4    # one column of a two-column paper
ROW_HEIGHT_IN   = 0.150  # per feature row (pitch, not type size)
LABEL_PT, TICK_PT, AXIS_PT = 8.5, 8.0, 9.0
PANEL_CHROME_IN = 0.50   # x tick labels + one-line axis label below the plot

# What the construct is called in the paper. The axis names this, never the
# fitting method (Bradley-Terry / Plackett-Luce) that produced the scores.
SCORE_LABEL = "robomorphism score"

FONT_NAME = "Atkinson Hyperlegible"
FONT_GLOBS = ("~/Library/Fonts/Atkinson*.ttf", "/Library/Fonts/Atkinson*.ttf",
              "~/.fonts/Atkinson*.ttf", "/usr/share/fonts/**/Atkinson*.ttf")


def use_legible_font(name=FONT_NAME):
    """Select Atkinson Hyperlegible, falling back with a note if it is absent.

    The family is not on matplotlib's search path by default even when the TTFs
    are installed, so the files are registered explicitly. Note for anyone
    extending this figure: the face has no Greek rho, so spell rank statistics
    out ("Spearman rho") rather than using the symbol.
    """
    for pattern in FONT_GLOBS:
        for path in glob.glob(os.path.expanduser(pattern), recursive=True):
            font_manager.fontManager.addfont(path)
    if name in {f.name for f in font_manager.fontManager.ttflist}:
        plt.rcParams["font.family"] = name
        return True
    print(f"note: '{name}' is not installed; falling back to the default face.")
    return False

# Diverging pair: red/blue poles about a neutral zero line. Validated for CVD
# separation (protan dE 21.6, normal dE 32.3) and >=3:1 contrast on white.
POS_COLOR = "#e34948"
NEG_COLOR = "#2a78d6"


def short_label(feature):
    """Coding-sheet name -> axis label.

    Drops the parenthetical gloss and the trailing '?', then forces sentence
    case: the sheet mixes conventions ("Hard Exterior" beside "Plastic
    exterior"), which reads as sloppy once the names are stacked in a column.
    """
    text = re.sub(r"\s*\(.*?\)", "", feature).rstrip("?").strip()
    return text[:1].upper() + text[1:].lower()


SKIP_COLS = {"Robot", "Link"}

# RobotDescriptors.csv marks a value nobody has looked up with "UNK".
# The numeric branch drops it when float() fails; the categorical branch has to
# filter it explicitly or "UNK" becomes a country of its own.
UNKNOWN = "UNK"

# Columns that are counts/continuous even though they look numeric
NUMERIC_COLS = {
    "Height (cm)", "Weight (kg)", "Year",
    "number of wheels", "number of legs", "number of arms", "number of eyes",
    # Counts, not flags: coded 0/2/4 and 0/1/2 respectively, so testing them as
    # binary would silently drop every robot with more than one.
    "number of feet", "number of grippers",
}

# Measurement type, for how the appendix tables are grouped. This is about
# presentation: it does not change which test a feature gets (see NUMERIC_COLS
# and CATEGORICAL_COLS below, which drive that).
#
# Note the two eye-geometry features are genuinely ordered (up > raised >
# center > low > down) but are still tested with Kruskal-Wallis, which treats
# their levels as unordered and so ignores that information.
ORDINAL_COUNT_PREFIX = "number of"
CONTINUOUS_COLS = {"Height (cm)", "Weight (kg)", "Year"}
ORDINAL_CATEGORY_COLS = {
    "Eye placement (up, raised, center, low, or down?)",
    "Distance between eyes (close, middle, far, opposite ends)",
}

CATEGORICAL_COLS = {
    "Country of Origin", "Most Prominent Color",
    "Eye placement (up, raised, center, low, or down?)",
    "Distance between eyes (close, middle, far, opposite ends)",
}

# ─── Load ─────────────────────────────────────────────────────────────────────

# ─── Robot-name reconciliation ───────────────────────────────────────────────
#
# The ratings CSVs and the descriptor table spell five robots differently: the
# short forms below are the canonical study names (they are what participants
# saw, and what data/responses.csv records), while the long forms come from the
# feature-coding spreadsheet. This is a permanent difference between the two
# sources, not stale data -- regenerating the ratings does not resolve it, and
# without this map those five robots drop out of every result.
#
# "Hexa" is a compatibility shim. Firestore document 9 is Boston Dynamics
# Handle, misnamed "Hexa" until it was corrected on 2026-08-28 (see the note in
# scripts/pull_data.py), and it collides with "HEXA" -- the Vincross hexapod --
# as soon as names are lowercased, so Handle's score used to overwrite HEXA's.
# The ratings files have since been regenerated and now say "Handle", so this
# entry is a no-op for current data; it is kept so an older ratings file still
# loads correctly instead of tripping the duplicate-key guard below. The match
# is exact-case: "HEXA" must never be remapped.
EXACT_NAME_FIXES = {"Hexa": "Handle"}

RATING_ALIASES = {
    "acm":             "ACM-R5H",
    "flapper nimble":  "Flapper Nimble+",
    "g1":              "Unitree G1",
    "go2":             "Unitree Go2",
    "mycobot":         "myCobot 280",
}


def canonical_robot(name):
    """Ratings-file robotName -> the spelling used in the descriptor table."""
    name = EXACT_NAME_FIXES.get(name.strip(), name.strip())
    return RATING_ALIASES.get(name.lower(), name).lower().strip()


def tex_escape(text):
    for char, repl in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"),
                       ("$", r"\$"), ("#", r"\#"), ("_", r"\_"),
                       ("{", r"\{"), ("}", r"\}"), ("~", r"\textasciitilde{}"),
                       ("^", r"\textasciicircum{}")):
        text = text.replace(char, repl)
    return text


def fmt_p(value):
    """APA-style p/q: no leading zero, and a threshold below .001."""
    return r"$<$.001" if value < 0.001 else f"{value:.3f}".lstrip("0")


def table_group(feature, kind):
    """Which appendix table a feature belongs in.

    Grouped by test rather than strictly by measurement type: the two
    ordered-level features are tested with Kruskal-Wallis, so they sit with the
    nominal ones and every table reports a single statistic. Their ordering is
    still marked, as a sub-heading inside that table.
    """
    if kind == "binary":
        return "binary"
    if feature.lower().startswith(ORDINAL_COUNT_PREFIX):
        return "ordinal"
    if feature in CONTINUOUS_COLS:
        return "continuous"
    return "categorical"


def _latex_rows(rows, aligns, widths):
    """Cell lists become aligned rows; a bare string is emitted verbatim.

    Full-span sub-headings have to bypass the column join -- a \\multicolumn
    followed by the remaining & delimiters is an "extra alignment tab" error.
    """
    out = []
    for row in rows:
        if isinstance(row, str):
            out.append(row)
        else:
            out.append(" & ".join(f"{c:{a}{w}}"
                                  for c, a, w in zip(row, aligns, widths)))
    return out


# The feature name wraps inside a fixed share of \columnwidth, so the table
# fits whatever column the template provides instead of assuming a width. The
# numeric columns are natural-width and right-aligned.
FEATURE_COLSPEC = r"p{0.30\columnwidth}rrrrr"

# Appended to every table caption. The scope caveat matters: kappa covers all
# 201 robots only for the features added in this work; the features inherited
# from MUFaSAA were double-coded only for the 35 robots MUFaSAA never included.
KAPPA_NOTE = (
    r" $\kappa$ is Cohen's kappa between the two raters' final codings, after a"
    r" review round in which disagreements were adjudicated against each"
    r" robot's image; it describes the agreement of the labels used here rather"
    r" than independent first-pass agreement. It covers all 201 robots for the"
    r" features added in this work and only the 35 newly coded robots for those"
    r" inherited from MUFaSAA, whose remaining rows have a single coder."
    r" ``n/a'' marks a feature with no variance, for which $\kappa$ is"
    r" undefined; ``---'' marks a column that was not rater-coded."
)


def _one_table(caption, label, colspec, header, rows, aligns, starred,
               size=None, colsep=None):
    cells = [r for r in rows if not isinstance(r, str)]
    widths = [max([len(header[i])] + [len(r[i]) for r in cells])
              for i in range(len(header))]
    # Narrower inter-column padding buys width back without shrinking type,
    # which is what keeps these inside a single column at readable size.
    prelude = "".join(
        [f"\\setlength{{\\tabcolsep}}{{{colsep}pt}}\n" if colsep else "",
         f"\\{size}\n" if size else ""])
    body = "\n".join(r + r" \\" for r in _latex_rows(rows, aligns, widths))
    head = " & ".join(f"{h:{a}{w}}" for h, a, w in zip(header, aligns, widths))
    note = ((r" \textbf{*}~significant at Benjamini--Hochberg FDR "
             f"$p_{{corr}} < {starred}$." + KAPPA_NOTE) if starred
            else KAPPA_NOTE)
    return f"""```latex
\\begin{{table}}[t]
\\centering
{prelude}\\caption{{{caption}{note}}}
\\label{{{label}}}
\\begin{{tabular}}{{{colspec}}}
\\toprule
{head} \\\\
\\midrule
{body}
\\bottomrule
\\end{{tabular}}
\\end{{table}}
```"""


def load_rater_kappa():
    """{feature: (kappa, n)} agreement between the two raters' final codings.

    kappa is None where it is undefined (both raters gave every robot the same
    single label, so there is no variance to correct for). n is the number of
    robots in the feature's coded scope, which differs by feature: the 23
    features added for this work were coded by both raters for all 201 robots,
    while the 40 inherited from MUFaSAA were double-coded only for the 35
    robots MUFaSAA never covered.
    """
    rater_a, rater_b, features = load_codings("final")
    out = {}
    for feature in features:
        pairs = build_pairs(rater_a, rater_b, feature)
        out[feature] = (cohens_kappa(pairs), len(pairs))
    return out


def fmt_kappa(kappa_by_feature, feature):
    """Kappa cell: a number, 'n/a' where undefined, '---' where not double-coded."""
    if feature not in kappa_by_feature:
        return "---"                      # metadata columns have no rater coding
    kappa, _ = kappa_by_feature[feature]
    return "n/a" if kappa is None else f"{kappa:.2f}"


def write_table(results, alpha, config, path=TABLE_PATH):
    """Emit every tested feature as booktabs tables, split by measurement type.

    Each table is sized to sit inside one column: the significance marker rides
    on the corrected-p column rather than taking one of its own, the test name
    becomes a sub-heading rather than a column, and inter-column padding is
    tightened -- all so the type can stay at a readable size.
    """
    def pcorr(r):
        """Corrected p, with the significance marker appended."""
        return fmt_p(r["q"]) + (r"~\textbf{*}" if r["q"] < alpha else "")

    def by_group(name):
        rows = [r for r in results if table_group(r["feature"], r["kind"]) == name]
        return sorted(rows, key=lambda r: -(r["effect"] if r["effect"] is not None else 0))

    kappa_by_feature = load_rater_kappa()
    kap = lambda r: fmt_kappa(kappa_by_feature, r["feature"])

    binary = by_group("binary")
    ordinal = by_group("ordinal")
    continuous = by_group("continuous")
    categorical = by_group("categorical")
    n_sig = sum(1 for r in results if r["q"] < alpha)

    # ── binary: two sequential tables ──
    # 52 rows at \small is about 650pt, taller than a page column, and
    # \footnotesize is too small to read comfortably; splitting keeps the type
    # readable and each half well inside one column.
    def bin_rows(rows):
        return [[tex_escape(short_label(r["feature"])), f"{r['n1']}/{r['n0']}",
                 f"${r['effect']:+.1f}$", fmt_p(r["p"]), pcorr(r), kap(r)]
                for r in rows]

    half = -(-len(binary) // 2)
    bin_tables = []
    for part, chunk in enumerate((binary[:half], binary[half:]), start=1):
        span = f"{part} of 2"
        bin_tables.append(_one_table(
            f"Binary robot features tested against the {SCORE_LABEL} "
            f"(Welch's $t$), {span}, ordered by effect. $n$ is present/absent; "
            f"$\\Delta$ is the difference in mean {SCORE_LABEL} "
            "(present $-$ absent)." if part == 1 else
            f"Binary robot features tested against the {SCORE_LABEL} "
            f"(Welch's $t$), {span}, continued from Table~\\ref{{tab:features-binary-1}}.",
            f"tab:features-binary-{part}", FEATURE_COLSPEC,
            ["Feature", "$n$", "$\\Delta$", "$p$", "$p_{corr}$", "$\\kappa$"],
            bin_rows(chunk), ["<", ">", ">", ">", ">", ">"],
            alpha if part == 1 else None, size="small", colsep=2))

    # ── count + continuous: all Spearman, so rho is the only statistic ──
    def rho_rows(rows):
        return [[tex_escape(short_label(r["feature"])), f"{r['n0']}",
                 f"${r['effect']:+.2f}$", fmt_p(r["p"]), pcorr(r), kap(r)]
                for r in rows]

    ord_rows = ([r"\multicolumn{6}{l}{\emph{Counts}}"]
                + rho_rows(ordinal)
                + [r"\multicolumn{6}{l}{\emph{Continuous}}"]
                + rho_rows(continuous))
    ord_table = _one_table(
        f"Count and continuous robot features tested against the {SCORE_LABEL} "
        "(Spearman rank correlation).",
        "tab:features-ordinal", FEATURE_COLSPEC,
        ["Feature", "$n$", "$\\rho$", "$p$", "$p_{corr}$", "$\\kappa$"],
        ord_rows, ["<", ">", ">", ">", ">", ">"], alpha, colsep=3)

    # ── categorical: every Kruskal-Wallis test, nominal and ordered together ──
    def cat_rows(rows):
        return [[tex_escape(short_label(r["feature"])), f"{r['n0']}",
                 f"{r['stat']:.2f}", fmt_p(r["p"]), pcorr(r), kap(r)]
                for r in rows]

    nominal = [r for r in categorical if r["feature"] not in ORDINAL_CATEGORY_COLS]
    ordered = [r for r in categorical if r["feature"] in ORDINAL_CATEGORY_COLS]
    cat_body = ([r"\multicolumn{6}{l}{\emph{Nominal levels}}"] + cat_rows(nominal)
                + ([r"\multicolumn{6}{l}{\emph{Ordered levels}}"] + cat_rows(ordered)
                   if ordered else []))
    cat_table = _one_table(
        f"Categorical robot features tested against the {SCORE_LABEL} "
        "(Kruskal--Wallis across levels, so there is no signed effect size). The "
        "last two features have ordered levels, which Kruskal--Wallis treats as "
        "unordered; a test for trend would have more power against them.",
        "tab:features-categorical", FEATURE_COLSPEC,
        ["Feature", "$n$", "$H$", "$p$", "$p_{corr}$", "$\\kappa$"],
        cat_body, ["<", ">", ">", ">", ">", ">"], alpha, colsep=3)

    md = f"""# Robomorphism feature tests (LaTeX)

All {len(results)} robot features tested against the {SCORE_LABEL}, from
`data/{config['path'].name}` and `data/combined/RobotDescriptors.csv`.
{n_sig} are significant at Benjamini--Hochberg FDR $p_{{corr}} < {alpha}$ and are
marked with an asterisk; the rest are listed so the multiple-comparison
denominator ({len(results)} tests) and the near-misses are on the record. The
companion figure plots only the significant binary features. Regenerate with
`python analysis/determine_important_robomorphic_features.py --save`.

Grouped by test: {len(binary)} binary (Welch's $t$), {len(ordinal)} count and
{len(continuous)} continuous (Spearman), {len(categorical)} categorical
(Kruskal--Wallis). The
binary set is split across two tables so it stays at a readable size and each
table fits inside one column; long feature names wrap rather than pushing the
table past the column edge.

`$n$` is present/absent for binary features and the number of robots with a
usable value for the rest -- height, weight and year are unrecorded for some
robots, so their $n$ is below the full sample.

## Binary features

{bin_tables[0]}

{bin_tables[1]}

## Count and continuous features

{ord_table}

## Categorical features

{cat_table}
"""
    path.write_text(md)
    return path, n_sig


def load_ratings(path, col_suffix, min_matches):
    data = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            m = int(row.get("robomorphism_matches", 0) or 0)
            if m >= min_matches:
                key = canonical_robot(row["robotName"])
                if key in data:
                    raise SystemExit(
                        f"{Path(path).name}: two rows map to '{key}'. Two robots "
                        "share a name once case is folded -- fix the ratings file "
                        "rather than letting one silently overwrite the other.")
                data[key] = float(row[f"robomorphism_{col_suffix}"])
    return data

def load_descriptors(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))

# ─── FDR correction (Benjamini-Hochberg) ─────────────────────────────────────

def fdr_correct(pvals):
    n = len(pvals)
    order = np.argsort(pvals)
    corrected = np.empty(n)
    cummin = np.inf
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        corrected[i] = min(cummin, pvals[i] * n / (rank + 1))
        cummin = corrected[i]
    return np.clip(corrected, 0, 1)

# ─── Main ─────────────────────────────────────────────────────────────────────

def main(ratings, min_matches, alpha, save):
    use_legible_font()
    config = RATINGS_CONFIG[ratings]
    rating_data = load_ratings(config["path"], config["col_suffix"], min_matches)
    desc_rows = load_descriptors(DESC_PATH)

    # Match robots
    matched = []
    for row in desc_rows:
        key = row["Robot"].lower().strip()
        if key in rating_data:
            matched.append({"rating": rating_data[key], **row})

    print(f"Matched robots: {len(matched)}  (ratings = {config['label']}, min_matches = {min_matches})\n")

    results = []
    cols = [c for c in desc_rows[0].keys() if c not in SKIP_COLS]

    for col in cols:
        raw = [r[col] for r in matched]

        # Parse values, skip unknowns
        if col in CATEGORICAL_COLS:
            pairs = [(v, r["rating"]) for v, r in zip(raw, matched)
                     if v.strip() and v.strip() != UNKNOWN]
            if not pairs:
                continue
            groups = {}
            for v, e in pairs:
                groups.setdefault(v, []).append(e)
            if len(groups) < 2:
                continue
            group_vals = [np.array(g) for g in groups.values() if len(g) >= 2]
            if len(group_vals) < 2:
                continue
            stat, p = stats.kruskal(*group_vals)
            kind, test = "categorical", "Kruskal-Wallis"
            effect = None

        elif col in NUMERIC_COLS:
            pairs = []
            for v, r in zip(raw, matched):
                try:
                    pairs.append((float(v), r["rating"]))
                except (ValueError, TypeError):
                    pass
            if len(pairs) < 5:
                continue
            xs, ys = zip(*pairs)
            stat, p = stats.spearmanr(xs, ys)
            kind, test = "numeric", "Spearman"
            effect = stat  # correlation coefficient

        else:
            # Binary
            pairs = []
            for v, r in zip(raw, matched):
                try:
                    pairs.append((int(float(v)), r["rating"]))
                except (ValueError, TypeError):
                    pass
            group0 = [e for v, e in pairs if v == 0]
            group1 = [e for v, e in pairs if v == 1]
            if len(group0) < 2 or len(group1) < 2:
                continue
            # Welch's t-test: compares the two group means without assuming
            # equal variances. Unlike the rank test it previously used, the
            # statistic and the reported effect now describe the same quantity.
            # group1 first so t carries the same sign as the reported effect.
            stat, p = stats.ttest_ind(group1, group0, equal_var=False)
            kind, test = "binary", "Welch t"
            effect = np.mean(group1) - np.mean(group0)
            if not np.isfinite(p):
                # Zero variance in a group leaves t undefined; NaN would also
                # corrupt the FDR ranking, so drop the feature instead.
                continue

        results.append({
            "feature": col,
            "kind":    kind,
            "test":    test,
            "stat":    stat,
            "p":       p,
            "effect":  effect,
            "n0":      len(group0) if kind == "binary" else len(pairs) if kind == "numeric" else sum(len(g) for g in group_vals),
            "n1":      len(group1) if kind == "binary" else None,
            "mean0":   np.mean(group0) if kind == "binary" else None,
            "mean1":   np.mean(group1) if kind == "binary" else None,
        })

    # FDR correction
    pvals = np.array([r["p"] for r in results])
    q_vals = fdr_correct(pvals)
    for r, q in zip(results, q_vals):
        r["q"] = q

    results.sort(key=lambda r: r["p"])
    sig = [r for r in results if r["q"] < alpha]

    # ── Print ─────────────────────────────────────────────────────────────────

    print(f"{'Feature':<45} {'Test':<14} {'Stat':>8} {'p':>8} {'q (FDR)':>9} {'Effect':>9}")
    print("-" * 100)
    for r in results:
        marker = " *" if r["q"] < alpha else "  "
        eff = f"{r['effect']:+.1f}" if r["effect"] is not None else "  n/a"
        print(f"{r['feature']:<45} {r['test']:<14} {r['stat']:>8.2f} {r['p']:>8.4f} {r['q']:>9.4f} {eff:>9}{marker}")

    print(f"\n{len(sig)} feature(s) significant at FDR q < {alpha}:")
    for r in sig:
        if r["kind"] == "binary":
            print(f"  {r['feature']}: mean {config['label']} {r['mean0']:.1f} (absent) vs {r['mean1']:.1f} (present), Δ={r['effect']:+.1f}")
        elif r["kind"] == "numeric":
            print(f"  {r['feature']}: ρ={r['effect']:+.3f}")
        else:
            print(f"  {r['feature']}: groups differ (Kruskal-Wallis)")

    if not sig:
        print("  (none — try --alpha 0.1 or --min-matches 2)")
        return

    # ── Diverging bar chart of significant features ───────────────────────────

    binary_sig = [r for r in sig if r["kind"] == "binary"]
    numeric_sig = [r for r in sig if r["kind"] == "numeric"]
    # The rank-based results (Spearman rho, Kruskal-Wallis) are deliberately not
    # plotted: rho and a mean rating difference are different scales, and one
    # chart gets one scale. They are named below so they stay visible.
    unplotted = [r for r in sig if r["kind"] != "binary"]
    if not binary_sig:
        print("\nNo significant binary features to plot.")
        return

    # Ascending, so barh puts the largest positive effect at the top.
    binary_sig.sort(key=lambda r: r["effect"])
    labels  = [short_label(r["feature"]) for r in binary_sig]
    effects = [r["effect"] for r in binary_sig]
    # Diverging: the bar's job is polarity, so the two arms take opposite hues
    # with the zero line as the neutral midpoint.
    colors  = [POS_COLOR if e > 0 else NEG_COLOR for e in effects]

    # Single-column figure: fixed narrow width, height driven by the bar count.
    height = ROW_HEIGHT_IN * len(labels) + PANEL_CHROME_IN
    fig, ax = plt.subplots(figsize=(COLUMN_WIDTH_IN, height), layout="constrained")
    fig.get_layout_engine().set(h_pad=0.02, w_pad=0.01)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    y = range(len(labels))
    # Bar height < 1 leaves a surface gap between neighbours -- no mark borders.
    ax.barh(y, effects, height=0.72, color=colors, linewidth=0)

    ax.set_yticks(list(y))
    ax.set_yticklabels(labels, fontsize=LABEL_PT)
    ax.set_ylim(-0.8, len(labels) - 0.2)
    ax.tick_params(axis="y", length=0, pad=2)
    ax.tick_params(axis="x", labelsize=TICK_PT, length=2, pad=1, color="#c9c7c1")

    # Recessive chrome: a light x-grid behind the bars, one zero rule, no box.
    ax.xaxis.grid(True, color="#e8e6e1", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.axvline(0, color="#8a8880", linewidth=0.8)
    ax.spines[["top", "right", "left", "bottom"]].set_visible(False)

    # The present-minus-absent convention lives in the caption and the table,
    # so the axis carries just the quantity and fits on one line.
    ax.set_xlabel(f"\u0394 mean {SCORE_LABEL}", fontsize=AXIS_PT)

    if unplotted:
        print(f"\nPlotted {len(binary_sig)}/{len(sig)} significant features. "
              "Not plotted (rank-based, different scale): "
              + ", ".join(f"{r['feature']} [{r['test']}]" for r in unplotted))

    if save:
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(OUT_PATH, dpi=300, facecolor="white")
        pdf = OUT_PATH.with_suffix(".pdf")          # vector, for the paper
        fig.savefig(pdf, facecolor="white")
        table, n_sig = write_table(results, alpha, config)
        print(f"Saved to {OUT_PATH}, {pdf.name} and {table.name} "
              f"({len(results)} features, {n_sig} significant)")
    else:
        plt.show()

# ─── CLI ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ratings",     type=str, default="pl", choices=list(RATINGS_CONFIG),
                        help="Morphism score to use: bt (data/bt_ratings.csv), or pl (data/pl_ratings.csv). Default pl -- the score reported in the paper")
    parser.add_argument("--min-matches", type=int,   default=2,    help="Minimum matches to include a robot (default 2)")
    parser.add_argument("--alpha",       type=float, default=0.05, help="FDR significance threshold (default 0.05)")
    parser.add_argument("--save",        action="store_true",      help="Save plot to results/figures/robomorphism_features.png")
    args = parser.parse_args()
    main(ratings=args.ratings, min_matches=args.min_matches, alpha=args.alpha, save=args.save)
