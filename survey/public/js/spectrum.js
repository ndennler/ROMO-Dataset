import { saveResponse } from "./storage.js";

// Set by initSpectrum()
let _spectrumRobots, _onComplete;

const modal = document.getElementById("image-modal");
const modalImg = document.getElementById("image-modal-img");

function openModal(src) { modalImg.src = src; modal.style.display = "flex"; }
function closeModal() { modal.style.display = "none"; modalImg.src = ""; }

modal.addEventListener("click", closeModal);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });

// Suppress the browser's default ghost image during drag
const transparentImg = new Image();
transparentImg.src = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7";

// SVG overlay for hover connection lines
const svgOverlay = document.createElementNS("http://www.w3.org/2000/svg", "svg");
svgOverlay.style.cssText = "position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:50;";
document.body.appendChild(svgOverlay);

const connectionLine = document.createElementNS("http://www.w3.org/2000/svg", "path");
connectionLine.setAttribute("stroke", "#FF91AF");
connectionLine.setAttribute("stroke-width", "2");
connectionLine.setAttribute("stroke-dasharray", "6 4");
connectionLine.setAttribute("fill", "none");
connectionLine.setAttribute("opacity", "0.8");
connectionLine.style.display = "none";
svgOverlay.appendChild(connectionLine);

function showConnectionLine(fromEl, toEl) {
  const a = fromEl.getBoundingClientRect();
  const b = toEl.getBoundingClientRect();
  const x1 = a.left + a.width / 2;
  const y1 = a.bottom;
  const x2 = b.left + b.width / 2;
  const y2 = b.top;
  const d = 20;
  connectionLine.setAttribute("d", `M ${x1} ${y1} L ${x1} ${y1 + d} L ${x2} ${y2 - d} L ${x2} ${y2}`);
  connectionLine.style.display = "";
}

function hideConnectionLine() {
  connectionLine.style.display = "none";
}

// Per-page state
let placements = {};
let draggingRobotId = null;
let previewEl = null;
let pageStartTime = null;

function shuffle(arr) {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

// ─── Public API ───────────────────────────────────────────────────────────────

export function initSpectrum({ onComplete }) {
  _onComplete = onComplete;

  setupEventListeners();
}

export function loadSpectrumPage(config, id, robots) {
  _spectrumRobots = robots;
  document.getElementById("spectrum-instructions").innerHTML = marked.parse(config.instructions);
  document.getElementById("spectrum-left-label").textContent = config.leftLabel;
  document.getElementById("spectrum-right-label").textContent = config.rightLabel;
  document.getElementById("spectrum-bar").dataset.spectrumId = id;

  placements = {};
  pageStartTime = Date.now();
  hidePreview();
  hideConnectionLine();
  document.getElementById("spectrum-bar").innerHTML = "";
  document.getElementById("spectrum-submit").disabled = true;
  renderRobotTiles();
}

// ─── Preview element (slides along bar during drag) ───────────────────────────

function showPreview(x, y) {
  const robot = _spectrumRobots.find(r => r.id === draggingRobotId);
  if (!robot) return;
  if (!previewEl) {
    previewEl = document.createElement("div");
    previewEl.className = "placed-robot";
    previewEl.style.cssText = "position:fixed;pointer-events:none;opacity:0.65;transform:translate(-50%,-50%);z-index:200;";
    previewEl.innerHTML = `<img src="/images/${robot.image}" alt="${robot.name}" />`;
    document.body.appendChild(previewEl);
  }
  previewEl.style.left = `${x}px`;
  previewEl.style.top  = `${y}px`;
}

function hidePreview() {
  previewEl?.remove();
  previewEl = null;
}

// ─── Internal ─────────────────────────────────────────────────────────────────

function renderRobotTiles() {
  const container = document.getElementById("robot-tiles");
  container.innerHTML = "";

  shuffle(_spectrumRobots).forEach(robot => {
    const tile = document.createElement("div");
    tile.className = "robot-tile";
    tile.dataset.robotId = robot.id;
    tile.draggable = true;
    tile.innerHTML = `<img src="/images/${robot.image}" alt="${robot.name}" />`;

    tile.addEventListener("mouseenter", () => {
      if (!(robot.id in placements)) return;
      const placedEl = document.querySelector(`.placed-robot[data-robot-id="${robot.id}"]`);
      if (placedEl) showConnectionLine(tile, placedEl);
    });
    tile.addEventListener("mouseleave", hideConnectionLine);
    tile.addEventListener("dragstart", (e) => {
      draggingRobotId = robot.id;
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setDragImage(transparentImg, 0, 0);
    });
    tile.addEventListener("dragend", () => {
      hidePreview();
      draggingRobotId = null;
    });
    tile.addEventListener("click", () => openModal(`/images/${robot.image}`));

    container.appendChild(tile);
  });
}

function placeRobotOnSpectrum(robotId, xPos, yPos) {
  document.querySelector(`.placed-robot[data-robot-id="${robotId}"]`)?.remove();
  placements[robotId] = { x: xPos, y: yPos };

  document.querySelector(`.robot-tile[data-robot-id="${robotId}"]`)?.classList.add("placed");

  const robot = _spectrumRobots.find(r => r.id === robotId);
  const bar = document.getElementById("spectrum-bar");

  const el = document.createElement("div");
  el.className = "placed-robot";
  el.dataset.robotId = robotId;
  el.style.left = `${xPos * 100}%`;
  el.style.top  = `${yPos * 100}%`;
  el.draggable = true;
  el.innerHTML = `<img src="/images/${robot.image}" alt="${robot.name}" />`;

  el.addEventListener("mouseenter", () => {
    const tileEl = document.querySelector(`.robot-tile[data-robot-id="${robotId}"]`);
    if (tileEl) showConnectionLine(tileEl, el);
  });
  el.addEventListener("mouseleave", hideConnectionLine);
  el.addEventListener("dragstart", (e) => {
    draggingRobotId = robotId;
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setDragImage(transparentImg, 0, 0);
    e.stopPropagation();
    setTimeout(() => el.classList.add("dragging"), 0);
  });
  el.addEventListener("dragend", () => {
    el.classList.remove("dragging");
    hidePreview();
    draggingRobotId = null;
  });
  el.addEventListener("click", (e) => { e.stopPropagation(); openModal(`/images/${robot.image}`); });

  bar.appendChild(el);

  if (Object.keys(placements).length === _spectrumRobots.length) {
    document.getElementById("spectrum-submit").disabled = false;
  }
}

function setupEventListeners() {
  const bar = document.getElementById("spectrum-bar");

  document.addEventListener("dragover", (e) => {
    if (!draggingRobotId) return;
    showPreview(e.clientX, e.clientY);
  });

  bar.addEventListener("dragover", (e) => {
    e.preventDefault();
    if (!draggingRobotId) return;
    showPreview(e.clientX, e.clientY);
    if (previewEl) {
      const tileEl = document.querySelector(`.robot-tile[data-robot-id="${draggingRobotId}"]`);
      if (tileEl) showConnectionLine(tileEl, previewEl);
    }
  });

  bar.addEventListener("drop", (e) => {
    e.preventDefault();
    hidePreview();
    if (!draggingRobotId) return;
    const rect = bar.getBoundingClientRect();
    const xPos = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const yPos = Math.max(0, Math.min(1, (e.clientY - rect.top)  / rect.height));
    placeRobotOnSpectrum(draggingRobotId, xPos, yPos);
    draggingRobotId = null;
  });

  document.getElementById("spectrum-submit").addEventListener("click", async () => {
    const spectrumId = bar.dataset.spectrumId;
    const leftLabel = document.getElementById("spectrum-left-label").textContent;
    const rightLabel = document.getElementById("spectrum-right-label").textContent;

    const data = {
      spectrumId,
      leftLabel,
      rightLabel,
      placements: Object.entries(placements).map(([robotId, pos]) => {
        const robot = _spectrumRobots.find(r => r.id === robotId);
        return { robotId, robotName: robot.name, x: pos.x, y: pos.y };
      }),
      timeSpentSeconds: Math.round((Date.now() - pageStartTime) / 1000),
    };

    const submit = document.getElementById("spectrum-submit");
    submit.disabled = true;   // a double click must not save the page twice
    try {
      await saveResponse("ranking", data);
      _onComplete();
    } catch (err) {
      console.error("Error saving response:", err);
      alert("Something went wrong. Please try again.");
      submit.disabled = false;
    }
  });
}
