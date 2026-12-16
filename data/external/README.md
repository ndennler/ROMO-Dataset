# Datasets to download

Some analyses use data from other projects. It is not redistributed here. Put the
downloads in this folder, then run `python run_all.py`. Analyses whose data is
missing are skipped. Please cite the original papers.

| Dataset | Where to get it | Save here as | Needed for |
|---|---|---|---|
| **MUFaSAA** | [MUFaSAA.zip](https://github.com/interaction-lab/robot-metaphors/raw/main/assets/data/downloadables/MUFaSAA.zip) from the [project site](https://interaction-lab.github.io/robot-metaphors) | `MUFaSAA.zip` (do not unzip) | Figures 4 and 6, Tables 2-4, machine- and robot-likeness validity |
| **ABOT** | [abotdatabase.info/collection](https://www.abotdatabase.info/collection): "Download" the list of all 251 robots | `abot.xlsx` | Human-likeness validity |
| **Löffler et al.** | No public download that we know of. Contact the authors of the [paper](https://doi.org/10.1145/3319502.3374788) | `realism.csv` | Animal-likeness validity |

From ABOT the scripts use each robot's name and human-likeness score. From
Löffler et al. they use `RobotID` and the three realism ratings (`Real1`,
`Real2`, `Real3`); `../loeffler_robot_names.csv` is our matching of their IDs to
robot names.

## References

- N. Dennler, C. Ruan, J. Hadiwijoyo, B. Chen, S. Nikolaidis, and M. Matarić.
  Design Metaphors for Understanding User Expectations of Socially Interactive
  Robot Embodiments. *ACM Transactions on Human-Robot Interaction* 12(2), 2023.
  https://doi.org/10.1145/3550489
- E. Phillips, X. Zhao, D. Ullman, and B. F. Malle. What is Human-like?
  Decomposing Robots' Human-like Appearance Using the Anthropomorphic roBOT
  (ABOT) Database. *HRI 2018*.
- D. Löffler, J. Dörrenbächer, and M. Hassenzahl. The Uncanny Valley Effect in
  Zoomorphic Robots: The U-Shaped Relation Between Animal Likeness and
  Likeability. *HRI 2020*. https://doi.org/10.1145/3319502.3374788
