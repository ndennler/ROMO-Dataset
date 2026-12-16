"""Sample sizes and study statistics reported in Sections 3.2, 3.4 and Appendix A.

Inputs:  data/rankings.csv, data/perception_ratings.csv, data/demographics_summary.csv
Output:  printed statistics

Usage:
    python analysis/study_summary.py
"""

from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent.parent / "data"

rank = pd.read_csv(DATA / "rankings.csv")
names = rank.filter(regex="Name$")
per_robot = names.stack().value_counts() / rank.spectrumID.nunique()
ties = rank.filter(regex="X$").nunique(axis=1) < names.notna().sum(axis=1)
print("Ranking study")
print(f"  participants              {rank.participant_id.nunique()}")
print(f"  ranking pages             {len(rank)}")
print(f"  robots                    {names.stack().nunique()}")
print(f"  mean rankings per robot   {per_robot.mean():.1f} per axis")
print(f"  pages containing a tie    {ties.sum()} ({100 * ties.mean():.1f}%)")

perc = pd.read_csv(DATA / "perception_ratings.csv")
minutes = perc.groupby("participant_id").timeSpentSeconds.sum().median() / 60
print("Perception study")
print(f"  participants with ratings {perc.participant_id.nunique()}")
print(f"  robots                    {perc.robotName.nunique()}")
print(f"  median time on ratings    {minutes:.1f} min")

print("\nDemographics (totals only)")
demo = pd.read_csv(DATA / "demographics_summary.csv")
print(demo.to_string(index=False))
