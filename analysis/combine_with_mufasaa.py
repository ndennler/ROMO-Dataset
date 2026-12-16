"""Build the 201-robot tables from our data and MUFaSAA's (Sections 3.1, 3.4).

ROMO covers MUFaSAA's 166 robots plus 35 new ones. MUFaSAA's values are not
redistributed here, so they are read from its official download.

Cleaning applied to MUFaSAA's features: "9" in a 0/1 column means missing and is
blanked; ear counts become presence; a range of wheels becomes its midpoint
("3-4" -> 3.5) or, if open-ended ("2+"), its lower bound.

Inputs:  data/external/MUFaSAA.zip, data/perception_averages.csv,
         data/romo_descriptors.csv
Outputs: data/combined/RobotAverages.csv, data/combined/RobotDescriptors.csv

Usage:
    python analysis/combine_with_mufasaa.py
"""

import re
import zipfile
from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent.parent / "data"
OUT = DATA / "combined"
METADATA = ["Link", "Height (cm)", "Weight (kg)", "Year", "Country of Origin"]


def read_mufasaa(name, **kwargs):
    with zipfile.ZipFile(DATA / "external" / "MUFaSAA.zip") as z, z.open(name) as f:
        return pd.read_csv(f, **kwargs)


def tidy(value):
    """Whole-number floats to ints, ranges to a single number."""
    value = value.strip()
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(?:\s*-\s*(\d+(?:\.\d+)?)|\+)?", value)
    if not m:
        return value
    low, high = float(m[1]), float(m[2] or m[1])
    return f"{(low + high) / 2:g}"


def main():
    OUT.mkdir(exist_ok=True)
    averages = pd.concat([read_mufasaa("RobotAverages.csv"),
                          pd.read_csv(DATA / "perception_averages.csv")], ignore_index=True)
    averages.to_csv(OUT / "RobotAverages.csv", index=False)

    ours = pd.read_csv(DATA / "romo_descriptors.csv", dtype=str, keep_default_na=False)
    theirs = read_mufasaa("RobotDescriptors.csv", dtype=str, keep_default_na=False).set_index("Robot")
    for column in theirs:
        values = theirs[column].str.strip()
        if column not in METADATA:
            values = values.map(tidy)
            if set(values) <= {"0", "1", "9", ""}:
                values = values.replace("9", "")
            if column == "Ears?":
                values = values.replace("2", "1")
        in_mufasaa = ours.Robot.isin(theirs.index)
        ours.loc[in_mufasaa, column] = ours.Robot[in_mufasaa].map(values)
    ours.to_csv(OUT / "RobotDescriptors.csv", index=False)
    print(f"{len(averages)} robots with ratings, {len(ours)} with features "
          f"({len(theirs)} from MUFaSAA)")


if __name__ == "__main__":
    main()
