// Renders MUFaSAA-style Likert/differential rating batteries for a single robot at a time.
// Parallel to spectrum.js, but for the "rating" page type used by perception.js.

import { saveResponse } from "./storage.js";

const modal = document.getElementById("image-modal");
const modalImg = document.getElementById("image-modal-img");

function openModal(src) { modalImg.src = src; modal.style.display = "flex"; }
function closeModal() { modal.style.display = "none"; modalImg.src = ""; }

modal.addEventListener("click", closeModal);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });

let _onComplete;

// Per-page state
let currentRatingType = null;
let currentRobot = null;
let currentConfig = null;
let touchedSliders = new Set();
let pageStartTime = null;

// ─── Public API ───────────────────────────────────────────────────────────────

export function initRating({ onComplete }) {
  _onComplete = onComplete;

  document.getElementById("rating-submit").addEventListener("click", handleSubmit);
  document.getElementById("rating-robot-tile").addEventListener("click", () => openModal(document.getElementById("rating-robot-image").src));
}

export function loadRatingPage(config, ratingType, robot) {
  currentConfig = config;
  currentRatingType = ratingType;
  currentRobot = robot;
  touchedSliders = new Set();
  pageStartTime = Date.now();

  const robotImg = document.getElementById("rating-robot-image");
  robotImg.onerror = () => console.error(`Failed to load robot image: /images/${robot.image} (robot: ${robot.name})`);
  robotImg.src = `/images/${robot.image}`;
  robotImg.alt = robot.name;
  document.getElementById("rating-instructions").innerHTML = marked.parse(config.instructions);

  renderWordBattery(config.wordBattery);
  renderDifferentials(config.differentials ?? []);
  renderTasks(config.tasks ?? null);

  document.getElementById("rating-submit").disabled = false;
}

// ─── Shared scale-row widget (mirrors demographics.js's slider pattern) ───────

function updateSliderFill(slider) {
  const pct = ((slider.value - slider.min) / (slider.max - slider.min)) * 100;
  const color = slider.classList.contains("untouched") ? "#bbb" : "#b6e2d3";
  slider.style.background = `linear-gradient(to right, ${color} ${pct}%, white ${pct}%)`;
}

// Builds one .scale-row for a single item and returns it plus a getValue() accessor.
// tickLabels, if given, replaces the numeric tick text 1:1 by position (must match
// the number of steps from min to max); otherwise ticks show the raw numeric value.
function buildScaleRow({ id, statementHtml, min, max, leftLabel, rightLabel, defaultValue, tickLabels }) {
  const row = document.createElement("div");
  row.className = "scale-row";
  const ticks = [];
  for (let v = min; v <= max; v++) ticks.push(v);

  row.innerHTML = `
    <p class="scale-statement">${statementHtml}</p>
    <div class="scale-options">
      <span class="scale-endpoint">${leftLabel}</span>
      <div class="slider-wrapper">
        <input type="range" id="${id}" min="${min}" max="${max}" step="1" value="${defaultValue}" class="scale-slider" />
      </div>
      <span class="scale-endpoint">${rightLabel}</span>
      <div class="scale-ticks">
        ${ticks.map((v, i) => `<span data-value="${v}">${tickLabels?.[i] ?? v}</span>`).join("")}
      </div>
    </div>
  `;

  const slider = row.querySelector(`#${id}`);
  slider.classList.add("untouched");
  updateSliderFill(slider);

  const tickEls = [...row.querySelectorAll(".scale-ticks span")];
  function highlightTick(value) {
    tickEls.forEach(t => t.classList.toggle("active", parseInt(t.dataset.value) === value));
  }

  slider.addEventListener("input", () => {
    if (!touchedSliders.has(id)) {
      touchedSliders.add(id);
      slider.classList.remove("untouched");
    }
    updateSliderFill(slider);
    highlightTick(parseInt(slider.value));
  });

  const wrapper = row.querySelector(".slider-wrapper");
  function setValueFromX(clientX) {
    const rect = wrapper.getBoundingClientRect();
    const thumbRadius = 9;
    const usableWidth = rect.width - thumbRadius * 2;
    const x = Math.max(0, Math.min(usableWidth, clientX - rect.left - thumbRadius));
    const range = max - min;
    slider.value = Math.round((x / usableWidth) * range) + min;
    slider.dispatchEvent(new Event("input"));
  }

  let dragging = false;
  row.addEventListener("mousedown", (e) => { e.preventDefault(); dragging = true; setValueFromX(e.clientX); });
  window.addEventListener("mousemove", (e) => { if (dragging) setValueFromX(e.clientX); });
  window.addEventListener("mouseup", () => { dragging = false; });

  return { row, slider };
}

// ─── Word battery (RoSAS-style: many short items sharing one prompt) ──────────

// 7-point agree/disagree labels for the word battery's -3..3 scale.
const AGREE_DISAGREE_LABELS = [
  "Strongly Disagree",
  "Disagree",
  "Slightly Disagree",
  "Neither Agree nor Disagree",
  "Slightly Agree",
  "Agree",
  "Strongly Agree",
];

function renderWordBattery(battery) {
  const container = document.getElementById("rating-battery");
  container.innerHTML = "";
  document.getElementById("rating-battery-prompt").textContent = battery.prompt;

  const mid = Math.round((battery.min + battery.max) / 2);
  const stepCount = battery.max - battery.min + 1;
  const tickLabels = stepCount === AGREE_DISAGREE_LABELS.length ? AGREE_DISAGREE_LABELS : undefined;

  battery.items.forEach((item, i) => {
    const id = `battery-${i}`;
    const { row } = buildScaleRow({
      id,
      statementHtml: item.label,
      min: battery.min,
      max: battery.max,
      leftLabel: battery.leftLabel,
      rightLabel: battery.rightLabel,
      defaultValue: mid,
      tickLabels,
    });
    row.dataset.key = item.key;
    container.appendChild(row);
  });
}

// ─── Differential single-item scales (social role, likeability, ambiguity, …) ─

function renderDifferentials(differentials) {
  const container = document.getElementById("rating-differentials");
  container.innerHTML = "";

  differentials.forEach((diff, i) => {
    const id = `diff-${i}`;
    const mid = Math.round((diff.min + diff.max) / 2);

    const tickLabels = [];
    for (let v = diff.min; v <= diff.max; v++) tickLabels.push(String(v));
    tickLabels[0] = diff.leftLabel;
    tickLabels[tickLabels.length - 1] = diff.rightLabel;
    if (diff.midLabel) tickLabels[mid - diff.min] = diff.midLabel;

    const { row } = buildScaleRow({
      id,
      statementHtml: diff.prompt,
      min: diff.min,
      max: diff.max,
      leftLabel: diff.leftLabel,
      rightLabel: diff.rightLabel,
      defaultValue: mid,
      tickLabels,
    });
    row.dataset.key = diff.key;
    // Items whose anchors are displayed reversed relative to the original MUFaSAA
    // scale; collectRatings() flips the value back before saving.
    if (diff.invert) {
      row.dataset.invert = "true";
      row.dataset.min = String(diff.min);
      row.dataset.max = String(diff.max);
    }
    container.appendChild(row);
  });
}

// ─── Open-ended task list (Study 3 only) ───────────────────────────────────────

function renderTasks(taskConfig) {
  const section = document.getElementById("rating-tasks-section");
  const container = document.getElementById("rating-tasks");
  container.innerHTML = "";

  if (!taskConfig) {
    section.style.display = "none";
    return;
  }
  section.style.display = "block";
  document.getElementById("rating-tasks-prompt").textContent = taskConfig.prompt;

  function addTaskInput() {
    const inputs = container.querySelectorAll("input");
    if (inputs.length >= taskConfig.max) return;
    const input = document.createElement("input");
    input.type = "text";
    input.className = "task-input";
    input.placeholder = `Task ${inputs.length + 1}`;
    container.appendChild(input);
  }

  for (let i = 0; i < taskConfig.min; i++) addTaskInput();

  const addBtn = document.getElementById("rating-tasks-add");
  addBtn.onclick = () => {
    addTaskInput();
    addBtn.style.display = container.querySelectorAll("input").length >= taskConfig.max ? "none" : "inline-block";
  };
  addBtn.style.display = "inline-block";
}

// ─── Submit ─────────────────────────────────────────────────────────────────

function collectRatings(selector) {
  const ratings = {};
  let allTouched = true;
  document.querySelectorAll(selector).forEach(row => {
    const key = row.dataset.key;
    const id = row.querySelector("input[type=range]").id;
    if (!touchedSliders.has(id)) {
      allTouched = false;
      return;
    }
    const raw = parseInt(row.querySelector("input[type=range]").value);
    // Store on the original MUFaSAA orientation (higher = more ambiguous / more
    // atypical) even when the anchors are shown reversed, so new responses pool
    // directly with the previously collected data.
    ratings[key] = row.dataset.invert === "true"
      ? Number(row.dataset.min) + Number(row.dataset.max) - raw
      : raw;
  });
  return { ratings, allTouched };
}

async function handleSubmit() {
  const { ratings: battery, allTouched: batteryTouched } = collectRatings("#rating-battery .scale-row");
  const { ratings: differentials, allTouched: diffTouched } = collectRatings("#rating-differentials .scale-row");

  let tasks = null;
  if (currentConfig.tasks) {
    tasks = [...document.querySelectorAll("#rating-tasks input")]
      .map(el => el.value.trim())
      .filter(v => v.length > 0);
    if (tasks.length < currentConfig.tasks.min) {
      alert(`Please list at least ${currentConfig.tasks.min} tasks.`);
      return;
    }
  }

  if (!batteryTouched || !diffTouched) {
    alert("Please respond to every item before continuing.\n\nMake sure to move each slider to indicate your response.");
    return;
  }

  const data = {
    robotId: currentRobot.id,
    robotName: currentRobot.name,
    ratingType: currentRatingType,
    ratings: { ...battery, ...differentials },
    tasks,
    timeSpentSeconds: Math.round((Date.now() - pageStartTime) / 1000),
  };

  document.getElementById("rating-submit").disabled = true;
  try {
    await saveResponse("perception", data);
    _onComplete();
  } catch (err) {
    console.error("Error saving rating response:", err);
    alert("Something went wrong. Please try again.");
    document.getElementById("rating-submit").disabled = false;
  }
}
