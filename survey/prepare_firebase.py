"""Copy the robot list and images into public/ before a Firebase deploy.

`firebase deploy` runs this for you (see firebase.json). Local use does not need it.
"""
import json
import re
import shutil
import sys

from server import HERE, ROOT, load_robots

PUBLIC = HERE / "public"
if re.search(r"^export const firebaseConfig = null", (PUBLIC / "js" / "config.js").read_text(encoding="utf-8"), re.M):
    sys.exit("Add your Firebase project's settings to survey/public/js/config.js first (see survey/README.md).")

robots = load_robots()
(PUBLIC / "images").mkdir(exist_ok=True)
for robot in robots:
    shutil.copyfile(ROOT / "images" / robot["image"], PUBLIC / "images" / robot["image"])
(PUBLIC / "robots.json").write_text(json.dumps(robots, indent=1), encoding="utf-8")
print(f"Prepared {len(robots)} robots for deployment.")
