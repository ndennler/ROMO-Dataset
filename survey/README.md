# ROMO surveys

The two web surveys behind the dataset:

- **Ranking** (`/`): each participant ranks 18 robots, six at a time, on human-,
  animal-, machine-, and robot-likeness.
- **Perception** (`/perception.html`): each participant rates one of 35 robots on
  social and functional scales.

## Run them on your computer

From the repository's main folder, with
[uv](https://docs.astral.sh/uv/getting-started/installation/):

```bash
uv run survey/server.py
```

The first run downloads the analysis packages too; after that it works offline. The
server itself needs only Python 3.8 or later and no packages, so
`python survey/server.py` also works, without installing anything.

Open http://localhost:8000 for the ranking survey or
http://localhost:8000/perception.html for the perception survey. Use a computer with
a mouse or trackpad, since ranking works by dragging. `--port` changes the port, and
`--host 0.0.0.0` lets other devices on your network open the survey.

Responses are saved in `survey/responses/` as each page is submitted. Git ignores
that folder, so they are not committed by accident.

| File | Contents |
|---|---|
| `ranking.jsonl`, `perception.jsonl` | Every submitted page, in full. Keep these: the CSV files are rebuilt from them |
| `rankings.csv`, `perception_ratings.csv` | Same columns as the files in `data/` |
| `ranking_demographics.csv`, `perception_demographics.csv` | One row per participant |
| `perception_tasks.csv` | Tasks typed by participants in the perception survey |
| `robot_counts.json` | How often each robot has been shown, used to keep coverage even |

To start over, stop the server and move or delete the folder.

To score your own rankings the way the paper does:

```bash
uv run analysis/fit_ratings.py --input survey/responses/rankings.csv --output my_ratings.csv
```

## Before collecting real data

- **Replace the consent forms.** `consent-ranking.md` and `consent-perception.md` in
  `public/survey_page_content/` are templates, not the forms used in the paper.
- **Protect the responses.** They include demographics and typed answers, which can
  identify people. Remove or summarize these before sharing anything.

## Change the surveys

| To change | Edit |
|---|---|
| Text, questions, and scales | `public/survey_page_content/` |
| Welcome page | `public/index.html`, `public/perception.html` |
| Number of robots, and page order | Top of `public/js/ranking.js`, `public/js/perception.js` |
| Robots | `data/robots.csv` and `images/`. For the perception survey, also `ROBOTS_TO_RATE` in `public/js/perception.js` |

## Use your own Firebase project

This puts the surveys online and saves responses to a database you control.

1. At https://console.firebase.google.com, create a project. Turn on **Firestore
   Database**, and the **Anonymous** sign-in method under **Authentication**.
2. In the project settings, add a web app and copy its `firebaseConfig` values into
   `public/js/config.js`, replacing `null`:
   ```js
   export const firebaseConfig = { apiKey: "...", authDomain: "...", projectId: "...", appId: "..." };
   ```
3. Install the [Firebase command-line tool](https://firebase.google.com/docs/cli),
   then deploy from this folder:
   ```bash
   cd survey
   firebase login
   firebase use --add
   uv run firebase deploy
   ```
   This uploads the site, the robot images, and the database rules. `uv run` supplies
   the Python that the deploy needs; plain `firebase deploy` uses your own. On Windows,
   change `python3` to `python` in `firebase.json` first.
4. To download the responses, create a service-account key (project settings, **Service
   accounts**). Keep it outside this repository, because it gives full access to your
   database. Then, from the repository's main folder:
   ```bash
   uv run --group firebase survey/export.py --firebase /path/to/key.json
   ```
   The CSV files go to `survey/responses/firebase/`.

Once `config.js` is filled in, `server.py` also saves to Firebase. Set it back to
`null` to save locally again.

**Prolific:** put your completion codes in `public/js/config.js`, and use this study
address: `https://YOUR_PROJECT.web.app/?PROLIFIC_PID={{%PROLIFIC_PID%}}&STUDY_ID={{%STUDY_ID%}}&SESSION_ID={{%SESSION_ID%}}`.
Participants' Prolific IDs are not saved, but the study and session IDs are.
