"""External validity of the four perceptual axes (Section 4.1, Appendix B.3).

  human-likeness    Pearson r with ABOT human-likeness
  animal-likeness   Pearson r with Loeffler et al. animal-likeness
  machine-likeness  robots whose top metaphor is an object vs. all others
  robot-likeness    robots whose top metaphor is a named robot vs. all others

The last two are one-sided Mann-Whitney U tests over the 166 MUFaSAA robots.
Each robot is assigned by its single most frequent metaphor, and named robots
are taken out of the object class, so the two groups are mutually exclusive.

Each check is skipped if its dataset has not been downloaded (see
data/external/README.md).

Inputs:  data/pl_ratings.csv, data/loeffler_robot_names.csv, data/external/
Output:  printed statistics

Usage:
    python analysis/validity.py
"""

import re
from pathlib import Path

import pandas as pd
from scipy import stats

from combine_with_mufasaa import read_mufasaa

DATA = Path(__file__).parent.parent / "data"
EXTERNAL = DATA / "external"

# Robots from popular culture that appear among MUFaSAA's metaphors.
ROBOT_NAMES = re.compile(
    r"\b(?:robot|android|asimo|bb-8|bb8|c-3po|c3po|baymax|wall-e|walle|eve|johnny 5|r2-d2|r2d2|"
    r"robocop|terminator|dalek|transformer|storm trooper|k9|goddard)\b", re.IGNORECASE)


def key(names):
    return names.str.lower().str.strip()


scores = pd.read_csv(DATA / "pl_ratings.csv")
scores.index = key(scores.robotName)



def correlate(axis, label, external):
    """Pearson r between one axis and an external per-robot score."""
    external = external[~external.index.duplicated(keep="last")]
    both = pd.concat([scores[f"{axis}_rating"], external], axis=1, join="inner").dropna()
    r, p = stats.pearsonr(both.iloc[:, 0], both.iloc[:, 1])
    print(f"{label}: r({len(both) - 2}) = {r:.3f}, p = {p:.2g}")


abot = next((f for f in (EXTERNAL / "abot.xlsx", EXTERNAL / "abot.csv") if f.exists()), None)
if abot:
    table = pd.read_excel(abot) if abot.suffix == ".xlsx" else pd.read_csv(abot)
    # Match "humanLikeness", "Human-Likeness Score", and similar headers.
    plain = {re.sub(r"[^a-z]", "", str(c).lower()): c for c in table.columns}
    name = next(c for k, c in plain.items() if k in ("name", "robotname", "robot"))
    value = next(c for k, c in plain.items() if k.startswith(("humanlikeness", "overallhumanlikeness")))
    correlate("anthropomorphism", "Human-likeness vs. ABOT",
              pd.to_numeric(table.set_index(key(table[name].astype(str)))[value], errors="coerce"))
else:
    print("Human-likeness vs. ABOT: skipped, data not downloaded")

if (EXTERNAL / "realism.csv").exists():
    realism = pd.read_csv(EXTERNAL / "realism.csv")
    # Average the three items within a response, then responses within a robot.
    likeness = realism.filter(regex="^Real[123]").mean(axis=1).groupby(realism.RobotID).mean()
    robots = pd.read_csv(DATA / "loeffler_robot_names.csv")
    correlate("zoomorphism", "Animal-likeness vs. Loeffler et al.",
              pd.Series(robots.RobotID.map(likeness).values, index=key(robots.robotName)).dropna())
else:
    print("Animal-likeness vs. Loeffler et al.: skipped, data not downloaded")

if not (EXTERNAL / "MUFaSAA.zip").exists():
    print("Machine- and robot-likeness: skipped, MUFaSAA not downloaded")
    raise SystemExit
robots = read_mufasaa("RobotAverages.csv")
robots.index = key(robots.Robot)
top = robots["METAPHOR1 NAME"].dropna().str.strip()
classes = read_mufasaa("MetaphorClassifications.csv").dropna()
classes = dict(zip(key(classes.METAPHOR), classes.CLASSIFICATION.str.strip().str.upper()))

named_robot = top.str.contains(ROBOT_NAMES)
group = top.str.lower().map(classes).where(~named_robot, "NAMED ROBOT")
print(f"\nTop metaphor of {len(top)} robots: {group.value_counts().to_dict()}")

for axis, label, level in [("mechanomorphism", "Machine-likeness", "OBJECT"),
                           ("robomorphism", "Robot-likeness", "NAMED ROBOT")]:
    score = scores[f"{axis}_rating"].loc[top.index]
    inside, outside = score[group == level], score[group != level]
    u, p = stats.mannwhitneyu(inside, outside, alternative="greater")
    print(f"{label}, {level.lower()} metaphor (n={len(inside)}) vs. others (n={len(outside)}): "
          f"Mdn {inside.median():.1f} vs. {outside.median():.1f}, U = {u:.0f}, p = {p:.2g}")
