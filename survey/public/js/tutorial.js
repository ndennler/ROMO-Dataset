const STEP_TEXT = [
  "Click any tile to preview it in full size.",
  "Click anywhere to close the preview.",
  "Drag a tile onto the ranking bar below.",
  "Drag a second tile onto the ranking bar.",
  "Now drag a tile already on the bar to reposition it.",
  "Place all remaining tiles left to right from smallest to largest, then click Next. Only horizontal position matters.",
];

let _onComplete;
let TILES = [];
let currentStep = 1;
const placed = {}; // tileId -> { x, y }
let draggingTileId = null;
let draggingSource = null;
let previewEl = null;

const modal = document.getElementById("image-modal");
const modalImg = document.getElementById("image-modal-img");
const tileDataUrls = {};

const transparentImg = new Image();
transparentImg.src = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7";

export function initTutorial({ onComplete }) {
  _onComplete = onComplete;
  TILES = generateTiles();
  TILES.forEach(n => { tileDataUrls[n] = makeTileDataUrl(n); });
  renderTrayTiles();
  setupBar();
  setupModalListener();
  setupSubmit();
  updateStepUI();
}

function generateTiles() {
  const nums = new Set();
  while (nums.size < 5) nums.add(Math.floor(Math.random() * 100) + 1);
  return [...nums];
}

function makeTileDataUrl(n) {
  const canvas = document.createElement("canvas");
  canvas.width = 480;
  canvas.height = 270;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#fde8ee";
  ctx.fillRect(0, 0, 480, 270);
  ctx.fillStyle = "#e05580";
  ctx.font = "bold 140px sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(String(n), 240, 135);
  return canvas.toDataURL();
}

function trayDragAllowed() { return currentStep === 3 || currentStep === 4 || currentStep === 6; }
function barDragAllowed()  { return currentStep === 5 || currentStep === 6; }

// ─── Preview element ──────────────────────────────────────────────────────────

function showPreview(bar, xPos, yPos) {
  if (!draggingTileId) return;
  if (!previewEl) {
    previewEl = document.createElement("div");
    previewEl.className = "placed-tutorial-tile";
    previewEl.style.opacity = "0.65";
    previewEl.style.pointerEvents = "none";
    const inner = document.createElement("div");
    inner.className = "tutorial-tile-inner";
    inner.textContent = draggingTileId;
    previewEl.appendChild(inner);
    bar.appendChild(previewEl);
  }
  previewEl.style.left = `${xPos * 100}%`;
  previewEl.style.top  = `${yPos * 100}%`;
}

function hidePreview() {
  previewEl?.remove();
  previewEl = null;
}

// ─── Tile rendering ───────────────────────────────────────────────────────────

function renderTrayTiles() {
  const container = document.getElementById("tutorial-tiles");
  container.innerHTML = "";
  TILES.forEach(n => {
    const tile = document.createElement("div");
    tile.className = "tutorial-tile";
    tile.dataset.id = n;
    if (placed[n] !== undefined) tile.classList.add("placed");
    tile.draggable = true;

    const inner = document.createElement("div");
    inner.className = "tutorial-tile-inner";
    inner.textContent = n;

    const label = document.createElement("p");
    label.textContent = n;

    tile.appendChild(inner);
    tile.appendChild(label);
    container.appendChild(tile);

    tile.addEventListener("click", () => {
      if (currentStep !== 1) return;
      openModal(n);
      advanceStep();
    });

    tile.addEventListener("dragstart", e => {
      if (!trayDragAllowed()) { e.preventDefault(); return; }
      draggingTileId = n;
      draggingSource = "tray";
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setDragImage(transparentImg, 0, 0);
    });
    tile.addEventListener("dragend", () => {
      hidePreview();
      draggingTileId = null;
      draggingSource = null;
    });
  });
}

function renderBarTiles() {
  const bar = document.getElementById("tutorial-bar");
  bar.querySelectorAll(".placed-tutorial-tile").forEach(el => el.remove());

  Object.entries(placed).forEach(([tileId, pos]) => {
    const n = parseInt(tileId);
    const el = document.createElement("div");
    el.className = "placed-tutorial-tile";
    el.style.left = `${pos.x * 100}%`;
    el.style.top  = `${pos.y * 100}%`;
    el.draggable = true;

    const inner = document.createElement("div");
    inner.className = "tutorial-tile-inner";
    inner.textContent = tileId;

    el.appendChild(inner);
    bar.appendChild(el);

    el.addEventListener("dragstart", e => {
      if (!barDragAllowed()) { e.preventDefault(); return; }
      draggingTileId = n;
      draggingSource = "bar";
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setDragImage(transparentImg, 0, 0);
      e.stopPropagation();
      setTimeout(() => el.classList.add("dragging"), 0);
    });
    el.addEventListener("dragend", () => {
      el.classList.remove("dragging");
      hidePreview();
      draggingTileId = null;
      draggingSource = null;
    });
  });
}

// ─── Bar setup ────────────────────────────────────────────────────────────────

function setupBar() {
  const bar = document.getElementById("tutorial-bar");

  bar.addEventListener("dragover", e => {
    e.preventDefault();
    if (!draggingTileId) return;
    const rect = bar.getBoundingClientRect();
    const xPos = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const yPos = Math.max(0, Math.min(1, (e.clientY - rect.top)  / rect.height));
    showPreview(bar, xPos, yPos);
  });

  bar.addEventListener("dragleave", e => {
    if (!bar.contains(e.relatedTarget)) hidePreview();
  });

  bar.addEventListener("drop", e => {
    e.preventDefault();
    hidePreview();
    if (!draggingTileId) return;
    const tileId = draggingTileId;
    const source = draggingSource;
    draggingTileId = null;
    draggingSource = null;

    const rect = bar.getBoundingClientRect();
    const xPos = Math.max(0.02, Math.min(0.98, (e.clientX - rect.left) / rect.width));
    const yPos = Math.max(0.02, Math.min(0.98, (e.clientY - rect.top)  / rect.height));

    const wasAlreadyPlaced = placed[tileId] !== undefined;
    placed[tileId] = { x: xPos, y: yPos };
    const newCount = Object.keys(placed).length;

    renderBarTiles();
    renderTrayTiles();

    if (currentStep === 3 && !wasAlreadyPlaced) advanceStep();
    else if (currentStep === 4 && !wasAlreadyPlaced && newCount >= 2) advanceStep();
    else if (currentStep === 5 && wasAlreadyPlaced && source === "bar") advanceStep();

    checkSubmitEnabled();
  });
}

// ─── Step UI ──────────────────────────────────────────────────────────────────

function advanceStep() {
  if (currentStep < STEP_TEXT.length) {
    currentStep++;
    updateStepUI();
  }
}

function updateStepUI() {
  document.getElementById("tutorial-step-counter").textContent = `Step ${currentStep} of ${STEP_TEXT.length}`;
  document.getElementById("tutorial-step-text").textContent = STEP_TEXT[currentStep - 1];
  document.getElementById("page-tutorial").dataset.step = currentStep;
  renderBarTiles();
  renderTrayTiles();
}

function checkSubmitEnabled() {
  const allPlaced = Object.keys(placed).length === TILES.length;
  document.getElementById("tutorial-submit").disabled = !(allPlaced && currentStep >= STEP_TEXT.length);
}

// ─── Modal ────────────────────────────────────────────────────────────────────

function openModal(n) {
  modalImg.src = tileDataUrls[n];
  modalImg.alt = `Tile ${n}`;
  modal.style.display = "flex";
}

function setupModalListener() {
  modal.addEventListener("click", () => {
    if (currentStep === 2) advanceStep();
  });
}

// ─── Submit & validation ──────────────────────────────────────────────────────

function setupSubmit() {
  document.getElementById("tutorial-submit").addEventListener("click", () => {
    const errorEl = document.getElementById("tutorial-error");
    errorEl.style.display = "none";

    const sorted = [...TILES].sort((a, b) => a - b);
    const positions = sorted.map(n => placed[n].x);
    const inOrder = positions.every((pos, i) => i === 0 || pos > positions[i - 1]);

    if (!inOrder) {
      errorEl.textContent = "Not quite! Make sure the tiles are arranged from smallest to largest, left to right.";
      errorEl.style.display = "block";
      return;
    }

    _onComplete();
  });
}
