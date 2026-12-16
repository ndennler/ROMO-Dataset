// Ranking survey (index.html): each participant ranks three sets of six robots on four scales.

import { assignRobots, initStorage, loadRobots, returnToProlific } from "./storage.js";
import { initSpectrum, loadSpectrumPage } from "./spectrum.js";
import { initDemographics } from "./demographics.js";
import { initTutorial } from "./tutorial.js";

// ─── Study Configuration ──────────────────────────────────────────────────────

const ROBOTS_PER_PAGE = 6;    // 4 or 6 robots shown per spectrum page
const ROBOTS_PER_ROW  = 3;    // 2 or 3 robots displayed per row in the tray
const NUM_ROBOT_SETS  = 3;    // number of robot sets (2 → 12 robots total, 3 → 18 robots total)
const RATIONALITY     = 1;    // softmax λ: higher → greedier toward unseen robots; 0 → uniform random

// ─── Page Order ───────────────────────────────────────────────────────────────
// Simple pages:   use a string →  "welcome" | "consent" | "tutorial" | "thank-you"
// Spectrum pages: generated automatically from NUM_ROBOT_SETS above

const SCALE_IDS = ["anthropomorphism", "zoomorphism", "mechanomorphism", "robomorphism"];

const PAGE_FLOW = [
  "welcome",
  "consent",
  "tutorial",
  ...Array.from({ length: NUM_ROBOT_SETS }, (_, s) =>
    SCALE_IDS.map(id => ({ type: "spectrum", id, robotSet: s }))
  ).flat(),
  "demographics",
  "thank-you",
];

// ─── State ────────────────────────────────────────────────────────────────────

let spectrumPages = {};
let selectedRobots = [];
let robotSets = [];

// ─── Page Navigation ──────────────────────────────────────────────────────────

const PAGE_ELEMENT_IDS = {
  "welcome":      "page-welcome",
  "consent":      "page-consent",
  "tutorial":     "page-tutorial",
  "spectrum":     "page-spectrum",
  "demographics": "page-demographics",
  "thank-you":    "page-thank-you",
};

let currentPageIndex = 0;

function pageType(entry) {
  return typeof entry === "string" ? entry : entry.type;
}

function showPage(type) {
  Object.values(PAGE_ELEMENT_IDS).forEach(id => {
    document.getElementById(id).style.display = "none";
  });
  document.getElementById(PAGE_ELEMENT_IDS[type]).style.display = "block";
}

function updateProgress() {
  const indicator = document.getElementById("progress-indicator");
  const text = document.getElementById("progress-text");
  if (currentPageIndex === 0) {
    indicator.style.display = "none";
    return;
  }
  const total = PAGE_FLOW.length - 1; // exclude "welcome"
  const current = currentPageIndex;   // 1-based since welcome is index 0
  indicator.style.display = "block";
  text.textContent = `Page ${current} of ${total}`;
}

function advance() {
  currentPageIndex++;
  if (currentPageIndex >= PAGE_FLOW.length) return;
  const entry = PAGE_FLOW[currentPageIndex];
  const type = pageType(entry);
  showPage(type);
  updateProgress();
  if (type === "spectrum") {
    loadSpectrumPage(spectrumPages[entry.id], entry.id, robotSets[entry.robotSet]);
  }
  if (type === "thank-you") returnToProlific("ranking");
}

// ─── Startup ──────────────────────────────────────────────────────────────────

async function loadMarkdown(file, elementId) {
  const res = await fetch(`survey_page_content/${file}`);
  const text = await res.text();
  document.getElementById(elementId).innerHTML = marked.parse(text);
}

loadMarkdown("consent-ranking.md", "consent-content");
loadMarkdown("thank-you.md", "thank-you-content");

const studyReadyPromise = (async () => {
  await initStorage();
  const [robots, config] = await Promise.all([
    loadRobots(),
    fetch("survey_page_content/spectrum-pages.json").then(r => r.json()),
  ]);
  spectrumPages = config;

  selectedRobots = await assignRobots("ranking", robots, ROBOTS_PER_PAGE * NUM_ROBOT_SETS, RATIONALITY);
  robotSets = Array.from({ length: NUM_ROBOT_SETS }, (_, i) =>
    selectedRobots.slice(i * ROBOTS_PER_PAGE, (i + 1) * ROBOTS_PER_PAGE)
  );
  selectedRobots.forEach(robot => { new Image().src = `/images/${robot.image}`; });

  const tilesEl = document.getElementById("robot-tiles");
  tilesEl.style.gridTemplateColumns = `repeat(${ROBOTS_PER_ROW}, 1fr)`;
  tilesEl.style.maxWidth = `calc(${ROBOTS_PER_ROW} * 320px + ${ROBOTS_PER_ROW - 1} * 1rem)`;

  initSpectrum({ onComplete: advance });
  await initDemographics({ study: "ranking", onComplete: advance });
  initTutorial({ onComplete: advance });
})();

async function advanceWhenReady() {
  try {
    await studyReadyPromise;
  } catch (err) {
    console.error("The survey could not start:", err);
    alert("The survey could not start. Please check that it is set up correctly, then reload the page.");
    return;
  }
  advance();
}

// ─── Welcome ──────────────────────────────────────────────────────────────────

document.getElementById("welcome-yes-btn").addEventListener("click", () => advanceWhenReady());

document.getElementById("welcome-no-btn").addEventListener("click", () => {
  document.getElementById("welcome-btn-row").style.display = "none";
  document.getElementById("welcome-ineligible-msg").style.display = "block";
});

// ─── Consent ──────────────────────────────────────────────────────────────────

document.getElementById("consent-btn").addEventListener("click", () => advanceWhenReady());
