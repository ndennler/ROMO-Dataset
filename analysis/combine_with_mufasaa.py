"""Combine our perception averages with MUFaSAA's (Section 3.4).

ROMO covers MUFaSAA's 166 robots plus 35 new ones. MUFaSAA's perception ratings
are not redistributed here, so they are read from its official download. Its
design features are already in data/romo_descriptors.csv.

Inputs:  data/external/MUFaSAA.zip, data/perception_averages.csv
Output:  data/combined/RobotAverages.csv

Usage:
    python analysis/combine_with_mufasaa.py
"""

import zipfile
from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent.parent / "data"
OUT = DATA / "combined"


def read_mufasaa(name, **kwargs):
    with zipfile.ZipFile(DATA / "external" / "MUFaSAA.zip") as z, z.open(name) as f:
        return pd.read_csv(f, **kwargs)


def main():
    OUT.mkdir(exist_ok=True)
    theirs = read_mufasaa("RobotAverages.csv")
    averages = pd.concat([theirs, pd.read_csv(DATA / "perception_averages.csv")], ignore_index=True)
    averages.to_csv(OUT / "RobotAverages.csv", index=False)
    print(f"{len(averages)} robots with ratings ({len(theirs)} from MUFaSAA)")


if __name__ == "__main__":
    main()
