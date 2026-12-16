// Perception survey (perception.html): each participant rates one robot on a social page,
// then a functional page, with the rating scales used by MUFaSAA.

import { assignRobots, initStorage, loadRobots, returnToProlific } from "./storage.js";
import { initRating, loadRatingPage } from "./rating.js";
import { initDemographics } from "./demographics.js";

// ─── Study Configuration ──────────────────────────────────────────────────────

const ROBOTS_PER_SESSION = 1; // one robot per participant (the original MUFaSAA studies used up to five)

// The robots to rate: the 35 in ROMO that MUFaSAA did not already cover.
const ROBOTS_TO_RATE = [
  "ACM", "Anafi", "Anymal", "Atlas", "Bittle", "Cassie", "Chaos", "Charlie", "Cog",
  "Cubelets", "Cyberdog 2", "Cyberone", "da Vinci", "Elios", "Expliner", "Fetch",
  "Flapper Nimble", "Furhat", "G1", "Go2", "Google Car", "Handle", "JACO", "Mirokai",
  "myCobot", "Paloma", "PR2", "Qoobo", "Reachy Mini", "Roomba", "Smartbird", "Stretch",
  "Toro", "UR", "Whiz",
];

// ─── Page Order ───────────────────────────────────────────────────────────────
// Each sampled robot gets a "social" rating page (RoSAS + gender + role/identity/likeability)
// followed by a "functional" rating page (EmCorp + ambiguity/atypicality + task list).

const PAGE_FLOW = [
  "welcome",
  "consent",
  "instructions",
  ...Array.from({ length: ROBOTS_PER_SESSION }, (_, i) => ([
    { type: "rating", ratingType: "social", robotIndex: i },
    { type: "rating", ratingType: "functional", robotIndex: i },
  ])).flat(),
  "demographics",
  "thank-you",
];

// ─── State ────────────────────────────────────────────────────────────────────

let ratingPages = {};
let selectedRobots = [];

// ─── Page Navigation ──────────────────────────────────────────────────────────

const PAGE_ELEMENT_IDS = {
  "welcome":      "page-welcome",
  "consent":      "page-consent",
  "instructions": "page-instructions",
  "rating":       "page-rating",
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
  window.scrollTo(0, 0);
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
  if (type === "rating") {
    const robot = selectedRobots[entry.robotIndex];
    loadRatingPage(ratingPages[entry.ratingType], entry.ratingType, robot);
  }
  if (type === "thank-you") returnToProlific("perception");
}

// ─── Startup ──────────────────────────────────────────────────────────────────

async function loadMarkdown(file, elementId) {
  const res = await fetch(`survey_page_content/${file}`);
  const text = await res.text();
  document.getElementById(elementId).innerHTML = marked.parse(text);
}

loadMarkdown("consent-perception.md", "consent-content");
loadMarkdown("thank-you.md", "thank-you-content");
loadMarkdown("perception-instructions.md", "instructions-content");

const studyReadyPromise = (async () => {
  await initStorage();
  const [robots, config] = await Promise.all([
    loadRobots(),
    fetch("survey_page_content/rating-pages.json").then(r => r.json()),
  ]);
  ratingPages = config;

  const eligible = robots.filter(r => ROBOTS_TO_RATE.includes(r.name));
  selectedRobots = await assignRobots("perception", eligible, ROBOTS_PER_SESSION);
  selectedRobots.forEach(robot => { new Image().src = `/images/${robot.image}`; });

  initRating({ onComplete: advance });
  await initDemographics({ study: "perception", onComplete: advance });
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

// ─── Instructions ─────────────────────────────────────────────────────────────

document.getElementById("instructions-btn").addEventListener("click", () => advance());
