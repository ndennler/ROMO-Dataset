# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["numpy==1.26.4", "scipy==1.14.0", "playwright>=1.45"]
# ///
"""Make the project page's methodology video (docs/methodology.mp4 and .jpg).

1. Runs the real ranking survey and replays one participant's ranking in it.
2. Fits the scores with analysis/fit_ratings.py after each of the rankings is added.
3. Draws scene.html frame by frame from both, and encodes the frames.

Needs Google Chrome and ffmpeg.

Usage:
    uv run video/make_video.py
    uv run video/make_video.py --preview 5 20 33    # only save stills at these seconds
"""
import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
import fit_ratings  # noqa: E402

AXIS = "robomorphism"
EXAMPLE = 508          # which robot-likeness ranking to replay, counting from 0
HEIGHTS = [.3, .68, .32, .7, .3, .66]   # heights on the bar are not in the data, and do not count
PORT, FPS = 8791, 30
FOOTAGE = {"width": 1180, "height": 850}


def fit():
    """The scores after 0, 1, 2, ... rankings, and the data the scenes need."""
    pages = [p for p in fit_ratings.load_placements(ROOT / "data" / "rankings.csv") if p["spectrumId"] == AXIS]
    names = sorted({n for p in pages for n, _ in p["robots"]})
    index = {n: i for i, n in enumerate(names)}
    steps = [fit_ratings.fit_pl(pages[:count], AXIS, index, len(names), 1.0)[0] for count in range(len(pages) + 1)]
    theta = steps[-1]
    # Each ranking as robot numbers, most robot-like first.
    orders = [[index[n] for n, _ in sorted(p["robots"], key=lambda r: -r[1])] for p in pages]
    with open(ROOT / "data" / "pl_ratings.csv", newline="") as f:
        scores = {r["robotName"]: float(r[f"{AXIS}_rating"]) for r in csv.DictReader(f)}
    scaled = (theta - theta.min()) / (theta.max() - theta.min()) * 100
    assert all(abs(s - scores[n]) < 0.1 for s, n in zip(scaled, names)), "does not match data/pl_ratings.csv"
    with open(ROOT / "data" / "robots.csv", newline="") as f:
        images = [(r["name"], r["image"].strip()) for r in csv.DictReader(f)]
    page_js = (ROOT / "docs" / "page.js").read_text()
    return {"names": names, "steps": [s.round(4).tolist() for s in steps], "orders": orders, "rankings": len(pages),
            "images": dict(images), "cells": {n: i for i, (n, _) in enumerate(images)},
            "example": sorted(pages[EXAMPLE]["robots"], key=lambda r: r[1]),
            "settle": re.search(r"function settle.*?\n}\n", page_js, re.S)[0]}


def film_survey(browser, example, images, folder):
    """Screenshots of the survey while the example ranking is dragged into place."""
    responses = folder / "responses"
    responses.mkdir()
    server = subprocess.Popen([sys.executable, str(ROOT / "survey" / "server.py"), "--port", str(PORT),
                               "--responses", str(responses)], stdout=subprocess.DEVNULL)
    try:
        time.sleep(1.5)
        page = browser.new_page(viewport=FOOTAGE, device_scale_factor=1.5)
        robots = [{"id": Path(images[n]).stem, "name": n, "image": images[n]} for n, _ in example]
        # Open straight on the robot-likeness page, with the example's six robots.
        page.route("**/js/ranking.js", lambda r: r.fulfill(content_type="text/javascript", body=f"""
            import {{ initSpectrum, loadSpectrumPage }} from "./spectrum.js";
            const config = await (await fetch("survey_page_content/spectrum-pages.json")).json();
            document.getElementById("page-welcome").style.display = "none";
            document.getElementById("page-spectrum").style.display = "block";
            const tiles = document.getElementById("robot-tiles");
            tiles.style.gridTemplateColumns = "repeat(3, 1fr)"; tiles.style.maxWidth = "820px";
            let seed = 3; Math.random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
            initSpectrum({{ onComplete() {{}} }});
            loadSpectrumPage(config["{AXIS}"], "{AXIS}", {json.dumps(robots)});"""))
        page.goto(f"http://localhost:{PORT}/")
        page.wait_for_selector(".robot-tile")
        page.wait_for_load_state("networkidle")
        page.evaluate("""() => { const c = document.createElement("div"); c.id = "cursor";
            c.style.cssText = "position:fixed;z-index:999;pointer-events:none;left:0;top:0";
            c.innerHTML = '<svg width="30" height="36" viewBox="0 0 20 24"><path d="M2 1v18l5-4 3 7 3-1-3-7h6z" fill="#111" stroke="#fff" stroke-width="1.5"/></svg>';
            document.body.append(c); }""")
        frames, at = 0, [1000, 800]

        def shoot(count=1):
            nonlocal frames
            first = folder / f"survey_{frames:04d}.jpg"
            page.screenshot(path=str(first), type="jpeg", quality=92)
            for i in range(1, count):
                shutil.copy(first, folder / f"survey_{frames + i:04d}.jpg")
            frames += count

        def glide(x, y, count):
            start = list(at)
            for i in range(1, count + 1):
                t = i / count
                t = t * t * (3 - 2 * t)
                at[:] = [start[0] + (x - start[0]) * t, start[1] + (y - start[1]) * t]
                page.mouse.move(*at)
                page.evaluate("([x, y]) => { cursor.style.transform = `translate(${x}px, ${y}px)`; }", at)
                shoot()

        def middle(selector):
            box = page.locator(selector).bounding_box()
            return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, box

        glide(960, 790, 1)
        shoot(25)
        order = [4, 1, 3, 0, 5, 2]             # any order: people could place them as they liked
        glide(*middle(f'.robot-tile[data-robot-id="{robots[order[0]]["id"]}"]')[:2], 18)
        for turn, i in enumerate(order):
            x, y, _ = middle(f'.robot-tile[data-robot-id="{robots[i]["id"]}"]')
            _, _, bar = middle("#spectrum-bar")
            glide(x, y, 2 if turn == 0 else 11)
            page.mouse.down()
            glide(bar["x"] + example[i][1] * bar["width"], bar["y"] + HEIGHTS[i] * bar["height"], 30 if turn == 0 else 18)
            page.mouse.up()
            page.wait_for_timeout(60)
            shoot(5)
        assert page.locator("#spectrum-bar .placed-robot").count() == 6
        glide(*middle("#spectrum-submit")[:2], 16)
        shoot(30)
        page.close()
        return frames
    finally:
        server.terminate()


def main(preview, thumbnail):
    data = fit()
    print(f"{data['rankings']} rankings")
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
        folder = Path(folder)
        browser = p.chromium.launch(channel="chrome")
        data["footage"] = film_survey(browser, data["example"], data["images"], folder)
        data["folder"], data["fps"] = folder.as_uri(), FPS
        page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1.5)
        page.on("pageerror", lambda e: print("scene.html:", e))
        page.add_init_script(f"window.DATA = {json.dumps(data)}")
        page.goto((ROOT / "video" / "scene.html").as_uri())
        length = page.evaluate("ready")
        print(f"{length:.1f} seconds")
        for second in preview or []:
            page.evaluate("t => render(t)", second)
            page.screenshot(path=f"preview_{second:g}.png")
        out = ROOT / "docs" / "methodology.mp4"
        if not preview and not thumbnail:
            encoder = subprocess.Popen(
                ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(FPS), "-i", "-",
                 "-vf", "scale=out_range=tv,format=yuv420p", "-c:v", "libx264", "-crf", "23", "-preset", "slow", "-g", str(4 * FPS), "-movflags", "+faststart",
                 str(folder / out.name)], stdin=subprocess.PIPE)
            for i in range(round(length * FPS)):
                page.evaluate("t => render(t)", i / FPS)
                encoder.stdin.write(page.screenshot(type="jpeg", quality=95))
            encoder.stdin.close()
            assert encoder.wait() == 0
            shutil.move(folder / out.name, out)     # only replace the old video once the new one is complete
            print(f"Saved {out.relative_to(ROOT)} ({out.stat().st_size / 1e6:.1f} MB)")
        if not preview:
            page.evaluate("thumbnail()")             # the picture shown before it plays
            page.screenshot(path=str(out.with_suffix(".jpg")), type="jpeg", quality=88)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--preview", nargs="+", type=float, metavar="SECOND", help="only save stills, in this folder")
    parser.add_argument("--thumbnail", action="store_true", help="only remake the picture shown before the video plays")
    args = parser.parse_args()
    main(args.preview, args.thumbnail)
