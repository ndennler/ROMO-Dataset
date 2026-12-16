"""Average the perception ratings per robot (Section 3.4, Appendix A.2).

Each participant's items are averaged within a subscale, then participants are
averaged within a robot. Compares the result with data/perception_averages.csv.

Inputs:  data/perception_ratings.csv, data/perception_averages.csv
Output:  printed comparison

Usage:
    python analysis/perception_averages.py
"""

from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent.parent / "data"

ratings = pd.read_csv(DATA / "perception_ratings.csv")
released = pd.read_csv(DATA / "perception_averages.csv").set_index("Robot")

SUBSCALES = {
    "PERCEPTION AND INTERPRETATION": r"^PI\d", "TACTILE INTERACTION AND MOBILITY": r"^TI\d",
    "NONVERBAL INTERACTION": r"^NV\d", "WARMTH": r"\(Warmth\)", "COMPETENCE": r"\(Competence\)",
    "DISCOMFORT": r"\(Discomfort\)", "AMBIGUITY": "^AMBIGUITY$", "ATYPICALITY": "^ATYPICALITY$",
    "MASCULINE": "^Masculine$", "FEMININE": "^Feminine$", "IDENTITY CLOSENESS": "^IDENTITY CLOSENESS$",
    "LIKEABILITY": "^LIKEABILITY$", "SOCIAL ROLE": "^ROLE$",
}
means = pd.DataFrame({f"AVERAGE {name} RATING": ratings.filter(regex=pattern).mean(axis=1)
                      for name, pattern in SUBSCALES.items()}).groupby(ratings.robotName).mean()

difference = (means - released[means.columns]).abs()
print(f"{len(means)} robots, {len(means.columns)} measures")
print(f"largest difference from perception_averages.csv: {difference.max().max():.6f}")
