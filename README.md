# ROMO: RObot-like MOrphology dataset

Data and code for *Robomorphic by Design: Measuring and Decomposing Robot-like
Design from Rankings Across 201 Robots* (Dennler, Bobu, and Correia, HRI 2027).

ROMO scores 201 robots from 0 to 100 on four perceptual axes: human-likeness,
animal-likeness, machine-likeness, and robot-likeness. The scores come from
rankings by 248 participants.

[Project page](https://ndennler.github.io/ROMO-Dataset/) | [Paper](docs/paper.pdf)

**If you only want the scores, use [`data/pl_ratings.csv`](data/pl_ratings.csv).**

## Reproduce the paper

With [uv](https://docs.astral.sh/uv/getting-started/installation/):

```bash
uv run run_all.py
```

The first run installs Python and the packages into `.venv/`, at the versions in
`uv.lock`. To run one script, use `uv run analysis/validity.py`, for example.

Without uv, use Python 3.10 to 3.12:

```bash
pip install -r requirements.txt
python run_all.py
```

Figure 4 and the validity checks also need data from other projects, which is not
redistributed here.
[`data/external/README.md`](data/external/README.md) says where to download it.
Without it, those steps are skipped and everything else still runs.

This takes under a minute on a laptop and writes everything to `results/`.

| Paper | Script | Output in `results/` |
|---|---|---|
| Sections 3.2, 3.4, Appendix A: sample sizes | `study_summary.py` | `logs/study_summary.txt` |
| Section 3.3: scores | `fit_ratings.py` | `data/pl_ratings.csv` (not in `results/`) |
| Section 3.4: perception averages | `perception_averages.py` | `logs/perception_averages.txt` |
| Section 4.1, Appendix B.3: validity | `validity.py` | `logs/validity.txt` |
| Table 1: reliability | `estimate_reliability.py` | `reliability_pl.csv` |
| Figure 1 | `figure1_spectrum.py` | `figures/figure1_spectrum.png` |
| Figure 3 | `pairwise_correlations.py` | `figures/pairwise_correlations.pdf` |
| Figure 4 | `attribute_correlations.py` | `figures/attribute_correlations.pdf` |
| Figure 5 | `figure5_extremes.py` | `figures/extremes_robomorphism_gallery.pdf` |
| Figure 6, Tables 2-4 | `feature_effects.py` | `figures/robomorphism_features.pdf`, `robomorphism_features_table.md` |
| Figure 8 | `regularization_sensitivity.py` | `figures/pl_reg_sensitivity.pdf` |
| Appendix B.4: coder agreement | `coder_agreement.py` | `logs/coder_agreement.txt` |

Figures 2 and 7 are screenshots of the survey interface, which is in [`survey/`](survey/).

### Known differences from the paper

- **Table 1.** Random splits depend on the order of participant IDs, which were
  randomized for release, so values differ slightly in the third decimal.
- **Ranking-study gender counts.** The paper counts five repeat submissions.
  `demographics_summary.csv` counts each person once, and covers the 241 of 248
  participants who completed the demographics page.
- **Perception-study participants.** The paper reports the 878 people who completed
  the demographics page at the end. `perception_ratings.csv` has 886: 876 of those
  878 (no ratings were saved for the other two), plus 10 who submitted one page of
  ratings and did not finish. Those 10 pages are part of the averages.
- **Human-likeness validity.** r is .888, printed as .88.

## Run the surveys

[`survey/`](survey/) has the two web surveys that collected this data. They run on
your own computer and save responses there:

```bash
uv run survey/server.py    # or: python survey/server.py
```

Then open http://localhost:8000. You can also connect your own Firebase project to
collect responses online. See [`survey/README.md`](survey/README.md).

## Project page

[`docs/`](docs/) is the [project page](https://ndennler.github.io/ROMO-Dataset/), which
GitHub Pages serves. Its text is in `docs/index.html`. If the scores or results change,
run `uv run docs/build.py` to update its data and images, and
`uv run video/make_video.py` (needs Google Chrome and ffmpeg) to update its video. To preview it, open
`docs/index.html` in a browser.

## Data

| File | Contents |
|---|---|
| `data/pl_ratings.csv` | Score and number of pairwise comparisons per robot and axis |
| `data/rankings.csv` | One row per ranking page. Robots are ordered left (least) to right (most); `X` is the position along the axis |
| `data/perception_ratings.csv` | One row per rating page: a participant's social or functional ratings of one robot |
| `data/perception_averages.csv` | Mean of those ratings for each of the 35 robots we added |
| `data/romo_descriptors.csv` | Coded design features for all 201 robots. We coded 23 new features for every robot, and MUFaSAA's features for our 35; MUFaSAA's values for its 166 robots are [included with permission](#mufasaas-features). `UNK` means unknown, and blank means missing in MUFaSAA |
| `data/feature_definitions.csv` | Definitions of the 23 added features. MUFaSAA's are in its `FeatureExplanation.csv` |
| `data/robots.csv` | Robot names, image files, and source links |
| `data/demographics_summary.csv` | Participant demographics, as totals |
| `data/coding/` | Both coders' feature codings, before and after disagreements were reviewed |
| `data/loeffler_robot_names.csv` | Our matching of Löffler et al.'s robot IDs to robot names |
| `data/external/` | Where to download the other datasets |
| `data/combined/` | Created by `combine_with_mufasaa.py`: perception averages for all 201 robots |
| `images/` | The image of each robot shown to participants |

In `perception_ratings.csv`, agreement items run from -3 to 3, and `ROLE`,
`IDENTITY CLOSENESS`, `LIKEABILITY`, `AMBIGUITY`, and `ATYPICALITY` from 1 to 9.
Each page has either the social or the functional items, so the others are blank.

The data files use construct names for the axes: `anthropomorphism` is
human-likeness, `zoomorphism` animal-likeness, `mechanomorphism`
machine-likeness, and `robomorphism` robot-likeness.

Five robots have longer names in `romo_descriptors.csv` than elsewhere: ACM-R5H
(ACM), Flapper Nimble+ (Flapper Nimble), Unitree G1 (G1), Unitree Go2 (Go2), and
myCobot 280 (myCobot).

### MUFaSAA's features

The values for MUFaSAA's 166 robots, in the columns from `Link` to `Low Shoulder-Hip
Ratio`, come from its `RobotDescriptors.csv` and are included with permission. We
cleaned them as follows: "9" in a 0/1 column means missing and is blanked; ear counts
become presence; and a range becomes its midpoint ("3-4" wheels -> 3.5) or, if
open-ended ("2+"), its lower bound. Please cite MUFaSAA if you use them.

## Privacy

- Participant IDs are random, and no key linking them to the original accounts is
  included. IDs starting `R` (ranking) and `P` (perception) are assigned
  separately, so people who took both studies cannot be matched.
- Recruitment-platform identifiers, session identifiers, and timestamps are removed.
- Demographics are given only as totals and cannot be joined to responses.
- The perception study also asked participants to type tasks they would expect
  each robot to do. Those free-text answers are not included.

## Sources

This work builds on MUFaSAA, ABOT, and the zoomorphic robot data of Löffler et
al.; please cite them too ([references](data/external/README.md#references)).
Robot images belong to their respective owners; see the links in
`data/robots.csv`.

## License

- **Code** (`analysis/`, `survey/`, `docs/`, `video/`, `run_all.py`): [MIT](LICENSE). The bundled marked
  library (MIT) and Atkinson Hyperlegible font keep their own licenses.
- **Data and results** (`data/`, `results/`):
  [CC BY 4.0](LICENSE-DATA). Please cite the paper if you use them.
- **Robot images** (`images/`, and where they appear in `results/` and `docs/`): not covered by
  either license. They remain the property of their respective owners.
- **Paper** (`docs/paper.pdf`): not covered by either license.
