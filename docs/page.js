// Draws the charts from data.js. No libraries.
const { axes, robots, features, correlations } = window.ROMO;
const $ = (id) => document.getElementById(id);
const make = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};
const svg = (tag, attrs = {}) => {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
};
const byName = new Map(robots.map((r) => [r.name.toLowerCase(), r]));

// ---- Robots from least to most robot-like (same choice as Figure 1) ----
for (const name of ["Geminoid DK", "Kiwi", "UR", "Moxie", "Kirobo", "Kobian", "Toro"]) {
  const r = byName.get(name.toLowerCase());
  const label = name === "UR" ? "UR5" : name;
  $("spectrum").append(make("li", {}, label, make("strong", { textContent: Math.round(r.scores[0]) }),
    make("img", { src: `robots/${r.image}`, alt: "" })));
}

// ---- Explorer ----
let axis = 0;
let selected = byName.get("pepper");
let spots = [];        // [{robot, x, y}] for the current axis and width
const swarm = $("swarm");
const grid = svg("g");
const dots = new Map(robots.map((r) => [r, svg("circle")]));
swarm.append(grid, ...dots.values());

function layout() {
  const width = $("plot").clientWidth;
  const radius = width < 500 ? 5 : 7;
  const pad = radius + 8;
  const placed = [];
  const step = radius * 2 + 0.5;
  for (const robot of [...robots].sort((a, b) => a.scores[axis] - b.scores[axis])) {
    const x = pad + (robot.scores[axis] / 100) * (width - 2 * pad);
    const near = placed.filter((p) => x - p.x < step);
    // Nearest free height to the middle line.
    const options = [0];
    for (const p of near) {
      const dy = Math.sqrt(step ** 2 - (x - p.x) ** 2) + 0.01;
      options.push(p.y + dy, p.y - dy);
    }
    const y = options.sort((a, b) => Math.abs(a) - Math.abs(b))
      .find((o) => near.every((p) => (x - p.x) ** 2 + (o - p.y) ** 2 >= step ** 2 - 0.01));
    placed.push({ robot, x, y });
  }
  const reach = Math.max(110, ...placed.map((p) => Math.abs(p.y))) + radius + 4;
  const height = reach * 2 + 28;
  swarm.setAttribute("viewBox", `0 0 ${width} ${height}`);
  swarm.style.height = `${height}px`;
  grid.replaceChildren();
  for (const tick of [0, 25, 50, 75, 100]) {
    const x = pad + (tick / 100) * (width - 2 * pad);
    grid.append(svg("line", { x1: x, x2: x, y1: 0, y2: reach * 2 }));
    const text = svg("text", { x, y: height - 8, "text-anchor": "middle" });
    text.textContent = tick;
    if (tick === 0) { text.setAttribute("x", 0); text.setAttribute("text-anchor", "start"); }
    if (tick === 100) { text.setAttribute("x", width); text.setAttribute("text-anchor", "end"); }
    grid.append(text);
  }
  spots = placed.map((p) => ({ ...p, y: p.y + reach }));
  for (const { robot, x, y } of spots) {
    const dot = dots.get(robot);
    dot.setAttribute("r", radius);
    dot.style.transform = `translate(${x}px, ${y}px)`;
  }
}

function select(robot) {
  dots.get(selected).classList.remove("on");
  selected = robot;
  const dot = dots.get(robot);
  dot.classList.add("on");
  swarm.append(dot);   // draw it on top
  const list = make("dl");
  axes.forEach((label, i) => {
    const current = i === axis ? "current" : "";
    const bar = make("i");
    bar.style.width = `${robot.scores[i]}%`;
    list.append(make("dt", { className: current, textContent: label }),
      make("dd", { className: current, textContent: robot.scores[i].toFixed(1) }),
      make("dd", { className: `bar ${current}`, ariaHidden: "true" }, bar));
  });
  const parts = [make("img", { src: `robots/${robot.image}`, alt: robot.name }),
    make("h3", { textContent: robot.name }), list];
  if (/^https?:/.test(robot.link)) parts.push(make("a", { href: robot.link, textContent: "About this robot" }));
  $("card").replaceChildren(...parts);
}

axes.forEach((label, i) => {
  const button = make("button", { type: "button", textContent: label, ariaPressed: String(i === axis) });
  button.addEventListener("click", () => {
    axis = i;
    [...$("axes").children].forEach((b, j) => { b.ariaPressed = String(j === i); });
    layout();
    select(selected);
  });
  $("axes").append(button);
});

function pick(event) {
  const box = swarm.getBoundingClientRect();
  const x = event.clientX - box.left, y = event.clientY - box.top;
  let best = null, distance = 30;
  for (const s of spots) {
    const d = Math.hypot(s.x - x, s.y - y);
    if (d < distance) { best = s.robot; distance = d; }
  }
  if (best && best !== selected) select(best);
}
swarm.addEventListener("pointermove", pick);
swarm.addEventListener("pointerdown", pick);
swarm.addEventListener("keydown", (event) => {
  const move = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
  if (!move) return;
  event.preventDefault();
  const next = spots[spots.findIndex((s) => s.robot === selected) + move];
  if (next) select(next.robot);
});
$("names").append(...robots.map((r) => make("option", { value: r.name })));
$("search").addEventListener("input", (event) => {
  const found = byName.get(event.target.value.trim().toLowerCase());
  if (found) select(found);
});
let lastWidth = 0;
new ResizeObserver(() => {
  if ($("plot").clientWidth !== lastWidth) { lastWidth = $("plot").clientWidth; layout(); }
}).observe($("plot"));
layout();
select(selected);

$("scores").append(
  make("thead", {}, make("tr", {}, ...["Robot", ...axes].map((t) => make("th", { scope: "col", textContent: t })))),
  make("tbody", {}, ...[...robots].sort((a, b) => b.scores[0] - a.scores[0]).map((r) =>
    make("tr", {}, make("td", { textContent: r.name }),
      ...r.scores.map((s) => make("td", { textContent: s.toFixed(1) }))))));

// ---- Design features ----
const signed = (n, digits) => (n < 0 ? "−" : "+") + Math.abs(n).toFixed(digits);
const ranked = [...features].sort((a, b) => b[3] - a[3]);
for (const [title, rows, color] of [["More robot-like", ranked.slice(0, 8), "var(--more)"],
                                    ["Less robot-like", ranked.slice(-8).reverse(), "var(--less)"]]) {
  const column = make("div", {}, make("h3", { textContent: title }));
  for (const [name, withIt, without, difference] of rows) {
    const bar = make("i");
    bar.style.cssText = `background:${color};width:${(Math.abs(difference) / 50) * 75}%`;
    column.append(make("div", { className: "row", title: `${withIt} robots with, ${without} without` },
      make("span", { textContent: name }), make("div", {}, bar, signed(difference, 0))));
  }
  $("features").append(column);
}

// ---- Correlations ----
const columns = ["Competence", "Warmth", "Discomfort", "Likeability", "Social Role", "Perception",
                 "Tactile Interaction", "Nonverbal Interaction", "Masculine", "Feminine"];
const mix = (r) => {          // white to red or blue
  const end = r > 0 ? [227, 73, 72] : [42, 120, 214];
  const t = Math.min(1, Math.abs(r) / 0.8);
  return `rgb(${end.map((c) => Math.round(245 + (c - 245) * t)).join(",")})`;
};
$("heatmap").append(
  make("colgroup", {}, make("col"), ...columns.map(() => make("col"))),
  make("thead", {}, make("tr", {}, make("td"), ...columns.map((c) => make("th", { scope: "col", textContent: c })))),
  make("tbody", {}, ...axes.map((label, i) => {
    const row = make("tr", { className: i === 0 ? "focus" : "" }, make("th", { scope: "row", textContent: label }));
    for (const c of columns) {
      const [r, stars] = correlations[label][c];
      const cell = make("td", {}, signed(r, 2).replace("0.", "."), make("small", { textContent: stars }));
      cell.style.background = mix(r);
      row.append(cell);
    }
    return row;
  })));

$("copy").addEventListener("click", async () => {
  await navigator.clipboard.writeText($("bibtex").textContent);
  $("copy").textContent = "Copied";
  setTimeout(() => { $("copy").textContent = "Copy BibTeX"; }, 2000);
});
