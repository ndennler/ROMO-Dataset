"""Turn survey responses into CSV files.

rankings.csv and perception_ratings.csv have the same columns as the files in
data/, so the analysis code can read them. server.py runs this after every page,
so you only need to run it yourself to download from your own Firebase project.

Usage:
    python survey/export.py                             # local responses
    python survey/export.py --firebase /path/to/key.json
        (needs firebase-admin: use `uv run --group firebase survey/export.py ...`,
        or pip install firebase-admin. Saves to survey/responses/firebase/)
"""
import argparse
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTENT = HERE / "public" / "survey_page_content"
STUDIES = ("ranking", "perception")


def rating_items():
    """Perception items, in the order participants see them."""
    pages = json.loads((CONTENT / "rating-pages.json").read_text(encoding="utf-8"))
    return [item["key"] for page in pages.values()
            for item in page["wordBattery"]["items"] + page["differentials"]]


def read_local(study, folder):
    path = folder / f"{study}.jsonl"
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def read_firebase(key):
    import firebase_admin
    from firebase_admin import credentials, firestore
    firebase_admin.initialize_app(credentials.Certificate(key))
    db = firestore.client()
    docs = {s: [d.to_dict() for d in db.collection(f"{s}_responses").stream()] for s in STUDIES}
    for d in (d for rows in docs.values() for d in rows):
        d["submittedAt"] = d["submittedAt"].isoformat()
    return docs


def write(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, columns, restval="")
        writer.writeheader()
        writer.writerows(rows)


def write_csvs(study, docs, folder):
    docs = sorted(docs, key=lambda d: (d["uid"], d["submittedAt"]))
    pages, people, tasks, trials = [], [], [], {}
    n_robots = max([6] + [len(d.get("placements", [])) for d in docs])
    n_statements = max([0] + [len(d["demographics"]["robotFamiliarity"]) for d in docs if "demographics" in d])

    for d in docs:
        if "demographics" in d:
            info = d["demographics"]
            people.append({
                "participant_id": d["uid"], "age": info["age"], "gender": ";".join(info["gender"]),
                "genderDescribe": info.get("genderDescribe") or "", "education": info["education"],
                **{f"RobotFam{i}": item["rating"] for i, item in enumerate(info["robotFamiliarity"], 1)}})
            continue
        trial = trials[d["uid"]] = trials.get(d["uid"], 0) + 1
        row = {"participant_id": d["uid"], "trial": trial, "timeSpentSeconds": d["timeSpentSeconds"]}
        if study == "ranking":
            row["spectrumID"] = d["spectrumId"]
            for i, p in enumerate(sorted(d["placements"], key=lambda p: p["x"]), 1):
                row[f"Robot{i}Name"], row[f"Robot{i}X"] = p["robotName"], p["x"]
        else:
            row.update(robotName=d["robotName"], ratingType=d["ratingType"], **d["ratings"])
            tasks += [{"participant_id": d["uid"], "robotName": d["robotName"], "task": t}
                      for t in d.get("tasks") or []]
        pages.append(row)

    folder.mkdir(parents=True, exist_ok=True)
    if study == "ranking":
        robots = [f"Robot{i}{k}" for i in range(1, n_robots + 1) for k in ("Name", "X")]
        write(folder / "rankings.csv", pages,
              ["participant_id", "trial", "spectrumID", "timeSpentSeconds"] + robots)
    else:
        write(folder / "perception_ratings.csv", pages,
              ["participant_id", "trial", "robotName", "ratingType", "timeSpentSeconds"] + rating_items())
        write(folder / "perception_tasks.csv", tasks, ["participant_id", "robotName", "task"])
    write(folder / f"{study}_demographics.csv", people,
          ["participant_id", "age", "gender", "genderDescribe", "education"]
          + [f"RobotFam{i}" for i in range(1, n_statements + 1)])
    return len(pages), len(people)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--firebase", metavar="KEY", help="service-account key of your own Firebase project")
    parser.add_argument("--responses", type=Path, default=HERE / "responses")
    args = parser.parse_args()
    cloud = read_firebase(args.firebase) if args.firebase else None
    out = args.responses / "firebase" if cloud else args.responses
    for s in STUDIES:
        n_pages, n_people = write_csvs(s, cloud[s] if cloud else read_local(s, args.responses), out)
        print(f"{s}: {n_pages} pages, {n_people} demographics forms -> {out}")
