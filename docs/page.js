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

// ---- A condensed Figure 1 ----
for (const name of ["Geminoid DK", "Kiwi", "Kirobo", "Toro"]) {
  const r = byName.get(name.toLowerCase());
  $("spectrum").append(make("li", {}, name,
    make("strong", { textContent: Math.round(r.scores[0]) }),
    make("img", { src: `robots/${r.image}`, alt: "" })));
}

// ---- Explorer ----
let axis = 0;
let selected = byName.get("pepper");
let locked = false;    // a locked robot stays in the side panel while the mouse moves
let radius, plotWidth, plotHeight;
let spots = [];        // [{robot, x, y}] for the current axis and width
const swarm = $("swarm");
const grid = svg("g");
const CELL = 160, COLUMNS = 15;      // how build.py lays out robots.webp
const dots = new Map(robots.map((r, i) => {
  const group = svg("g", { class: "robot" });
  const picture = svg("svg", { viewBox: `${(i % COLUMNS) * CELL} ${Math.floor(i / COLUMNS) * CELL} ${CELL} ${CELL}` });
  picture.append(svg("image", { href: "robots.webp", width: COLUMNS * CELL, height: Math.ceil(robots.length / COLUMNS) * CELL }));
  group.append(svg("circle"), picture);
  return [r, group];
}));
swarm.append(grid, ...dots.values());

// Put a robot at its spot; the selected one is enlarged and kept inside the plot.
function place(spot) {
  if (!spot) return;    // not drawn yet
  const { robot, x, y } = spot;
  const zoom = robot === selected ? 3.5 : 1;
  const edge = radius * zoom + 2;
  const inside = (v, max) => Math.min(Math.max(v, edge), max - edge);
  dots.get(robot).style.transform =
    `translate(${inside(x, plotWidth)}px, ${inside(y, plotHeight)}px) scale(${zoom})`;
}

// A small force simulation: each robot is pulled firmly to its score and gently to
// the middle line, while robots that touch push each other apart. None may end up
// more than `drift` pixels (1.5 points) from its true score. The starting
// heights are scattered but fixed, so the layout is the same on every visit.
function settle(nodes, drift) {
  const gap = radius * 2 + 1;
  nodes.sort((a, b) => a.x - b.x);
  nodes.forEach((n, i) => { n.home = n.x; n.y = (((i * 0.618034) % 1) - 0.5) * radius * 24; });
  const rounds = 400;
  for (let round = 0; round < rounds; round++) {
    const pull = Math.max(0, 1 - round / (rounds * 0.85));   // ends with mostly pushing
    for (const n of nodes) {
      n.x += (n.home - n.x) * (0.03 + 0.22 * pull);
      n.y -= n.y * 0.04 * pull;
    }
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i], b = nodes[j];
        if (b.home - a.home > gap + 2 * drift) break;   // too far apart to touch
        const dx = b.x - a.x, dy = b.y - a.y;
        const distance = Math.hypot(dx, dy) || 0.01;
        if (distance >= gap) continue;
        const push = ((gap - distance) / distance) * 0.5;
        a.x -= dx * push * 0.5; b.x += dx * push * 0.5;
        a.y -= dy * push; b.y += dy * push;
      }
    }
    for (const n of nodes) n.x = Math.min(Math.max(n.x, n.home - drift), n.home + drift);
  }
  return nodes;
}

function layout() {
  const width = $("plot").clientWidth;
  if (!width) return;   // its tab is closed
  radius = width < 500 ? 10 : 15;
  const pad = radius + 3;
  const placed = settle(robots.map((robot) => ({
    robot, x: pad + (robot.scores[axis] / 100) * (width - 2 * pad) })), 0.015 * (width - 2 * pad));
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
  [plotWidth, plotHeight] = [width, reach * 2];
  for (const spot of spots) {
    const [circle, image] = dots.get(spot.robot).children;
    circle.setAttribute("r", radius);
    const size = radius * 1.9;
    for (const [k, v] of Object.entries({ x: -size / 2, y: -size / 2, width: size, height: size })) image.setAttribute(k, v);
    place(spot);
  }
}

function select(robot) {
  const previous = selected;
  selected = robot;
  dots.get(previous).classList.remove("on");
  place(spots.find((s) => s.robot === previous));
  const dot = dots.get(robot);
  dot.classList.add("on");
  if (swarm.lastChild !== dot) swarm.append(dot);   // draw it on top
  place(spots.find((s) => s.robot === robot));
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
  parts.push(make("p", { id: "hint" }));
  $("card").replaceChildren(...parts);
  lock(locked);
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

function lock(on) {
  locked = on;
  swarm.classList.toggle("locked", on);
  $("hint").textContent = on ? "Selected. Click again to deselect." : "Click to select the robot.";
}

// The robot under the mouse. The selected robot is enlarged, so it covers its neighbors when locked.
function robotAt(event) {
  const box = swarm.getBoundingClientRect();
  const x = event.clientX - box.left, y = event.clientY - box.top;
  if (locked) {
    const ring = dots.get(selected).firstChild.getBoundingClientRect();
    if (Math.hypot(event.clientX - ring.x - ring.width / 2, event.clientY - ring.y - ring.height / 2) <= ring.width / 2) return selected;
  }
  let best = null, distance = 30;
  for (const s of spots) {
    const d = Math.hypot(s.x - x, s.y - y);
    if (d < distance) { best = s.robot; distance = d; }
  }
  return best;
}
swarm.addEventListener("pointermove", (event) => {
  if (locked || event.pointerType === "touch") return;
  const robot = robotAt(event);
  if (robot && robot !== selected) select(robot);
});
// Click a robot to lock it, and click it or an empty spot to release it. Clicking another robot locks that one.
swarm.addEventListener("click", (event) => {
  const robot = robotAt(event);
  if (!robot || (locked && robot === selected)) return lock(false);
  if (robot !== selected) select(robot);
  lock(true);
});
// Keep clicks from focusing the plot, which would outline it. The Tab key still does.
swarm.addEventListener("mousedown", (event) => event.preventDefault());
swarm.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") { event.preventDefault(); return lock(!locked); }
  if (event.key === "Escape") return lock(false);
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
  if ($("plot").clientWidth && $("plot").clientWidth !== lastWidth) {
    lastWidth = $("plot").clientWidth;
    layout();
    // Animate changes of axis, but not the first drawing.
    setTimeout(() => swarm.classList.add("ready"), 100);
  }
}).observe($("plot"));
layout();
select(selected);

// ---- Design features ----
const signed = (n, digits) => (n < 0 ? "−" : "+") + Math.abs(n).toFixed(digits);
const EXAMPLES = 5;
// Examples spread evenly over a group's scores, so they show its range and not just its extremes.
// Each turn moves on to the next robot in every part of that range.
function examplesOf(group, turn) {
  const sorted = [...group].sort((a, b) => a.scores[0] - b.scores[0]);
  const count = Math.min(EXAMPLES, sorted.length);
  return Array.from({ length: count }, (_, k) => {
    const start = Math.floor((k * sorted.length) / count), end = Math.floor(((k + 1) * sorted.length) / count);
    return sorted[start + ((Math.floor((end - start) / 2) + turn) % (end - start))];
  });
}
function showFeature(feature, turn = 0) {
  const [name, , , , definition, coded] = feature;
  for (const [f, row] of featureRows) row.setAttribute("aria-pressed", String(f === feature));
  const group = (title, value) => {
    const members = robots.filter((_, i) => coded[i] === value);
    const mean = members.reduce((sum, r) => sum + r.scores[0], 0) / members.length;
    return make("section", {},
      make("h4", {}, title, make("span", { textContent: `${members.length} robots, average score ${mean.toFixed(0)}` })),
      make("ul", {}, ...examplesOf(members, turn).map((r) => make("li", {},
        make("img", { src: `robots/${r.image}`, alt: "" }), make("span", { textContent: r.name }),
        make("strong", { textContent: Math.round(r.scores[0]) })))));
  };
  const more = make("button", { type: "button", textContent: "Show other robots" });
  more.addEventListener("click", () => { showFeature(feature, turn + 1); $("feature").querySelector("button").focus(); });
  $("feature").replaceChildren(
    make("h3", { textContent: name }), make("p", { textContent: definition }),
    group("With", "1"), group("Without", "0"), more);
}
const featureRows = new Map();
for (const [title, rows, color] of [["More robot-like", features.filter((f) => f[3] > 0), "var(--more)"],
                                    ["Less robot-like", features.filter((f) => f[3] < 0).reverse(), "var(--less)"]]) {
  $("feature-list").append(make("h3", { textContent: title }));
  for (const feature of rows) {
    const [name, , , difference] = feature;
    const bar = make("i");
    bar.style.cssText = `background:${color};width:calc((100% - 2.8rem) * ${Math.abs(difference) / 50})`;
    const row = make("button", { type: "button", className: "row" },
      make("span", { textContent: name }), make("span", { className: "amount" }, bar, signed(difference, 0)));
    row.addEventListener("click", () => {
      showFeature(feature);
      if (innerWidth <= 800) $("feature").scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
    featureRows.set(feature, row);
    $("feature-list").append(row);
  }
}
showFeature(features[0]);

// ---- Correlations ----
// Same order as Figure 4, one kind of rating at a time.
const groups = [
  { name: "Social", scale: "RoSAS scale", paper: "https://doi.org/10.1145/2909824.3020208", cite: "Carpinella et al., 2017",
    takeaway: "Robot-likeness had the strongest correlation with competence of the four perceptual axes. Unlike human-likeness, it was not linked to discomfort, and unlike machine-likeness, it was not linked to lower warmth.",
    ratings: [["Warmth", "friendly and sociable", "were rated warmer", "were rated less warm"], ["Competence", "capable and intelligent", "were rated more competent", "were rated less competent"], ["Discomfort", "awkward, strange, or scary", "were rated more discomforting", "were rated less discomforting"]] },
  { name: "Functional", scale: "EmCorp scale", paper: "https://doi.org/10.1145/3171221.3171242", cite: "Hoffmann et al., 2018",
    takeaway: "People expected more human-like robots to be able to do more, and more animal-like robots to do less. More robot-like robots were also expected to do more, especially tactile interaction.",
    ratings: [["Perception", "can sense its surroundings", "were rated more perceptive", "were rated less perceptive"], ["Tactile Interaction", "can touch and move things", "were rated more able to touch and move things", "were rated less able to touch and move things"], ["Nonverbal Interaction", "can use gesture and gaze", "were rated more able to use gesture and gaze", "were rated less able to use gesture and gaze"]] },
  { name: "Gender", scale: "MUFaSAA questions", paper: "https://doi.org/10.1145/3550489", cite: "Dennler et al., 2023",
    takeaway: "More human-, machine-, and robot-like robots were seen as more masculine. More machine-like and robot-like robots were also seen as less feminine.",
    ratings: [["Masculine", "", "were rated more masculine", "were rated less masculine"], ["Feminine", "", "were rated more feminine", "were rated less feminine"]] },
  { name: "User-oriented", scale: "MUFaSAA questions", paper: "https://doi.org/10.1145/3550489", cite: "Dennler et al., 2023",
    takeaway: "More robot-like and machine-like robots were liked slightly more. More human-like and robot-like robots were seen as having a higher social role, and more animal-like robots a lower one.",
    ratings: [["Likeability", "how much people like it", "were rated more likeable", "were rated less likeable"], ["Social Role", "a superior, not a subordinate", "were rated higher in status", "were rated lower in status"]] },
];
// Robots spread from about 0 to 100 on each axis. Robot-likeness has the same four as the top of the page.
const examples = {
  "Human-likeness": ["Roomba", "Cozmo", "Kibo", "Geminoid F"],
  "Animal-likeness": ["Sophia", "Nao", "Blossom", "Furby"],
  "Machine-likeness": ["Leonardo", "Aibo", "Roomba", "da Vinci"],
  "Robot-likeness": ["Geminoid DK", "Kiwi", "Kirobo", "Toro"],
};
const mix = (r) => {          // white to red or blue
  const end = r > 0 ? [227, 73, 72] : [42, 120, 214];
  const t = Math.min(1, Math.abs(r) / 0.8);
  return `rgb(${end.map((c) => Math.round(245 + (c - 245) * t)).join(",")})`;
};
const kindOf = (label) => label.replace("-likeness", "-like").toLowerCase();
// What one correlation means, in words. The cutoffs are Cohen's.
function meaningOf(label, r, stars, higher, lower) {
  if (!stars) return [make("b", { textContent: "No clear link" })];
  const size = Math.abs(r), strength = size >= .5 ? "Strong" : size >= .3 ? "Moderate" : "Weak";
  return [make("b", { textContent: `${strength} link` }), "More ", make("span", { className: "whole", textContent: kindOf(label) }), ` robots ${r > 0 ? higher : lower}`];
}
function miniSpectrum(label) {
  const kind = kindOf(label);
  const pictures = examples[label].map((name) => {
    const r = byName.get(name.toLowerCase());
    return make("img", { src: `robots/${r.image}`, alt: "", title: `${r.name}: ${Math.round(r.scores[axes.indexOf(label)])}` });
  });
  return make("div", { className: "mini" },
    make("div", { className: "pictures" }, ...pictures), make("div", { className: "scale" }),
    make("div", { className: "ends" }, make("span", { textContent: `Least ${kind}` }), make("span", { textContent: `Most ${kind}` })));
}
const rows = Object.keys(examples).map((label) => ({ label,
  header: make("th", { scope: "row" }, make("span", { className: "label", textContent: label }), miniSpectrum(label)) }));

let shown = groups[0];
function showGroup(group) {
  shown = group;
  [...$("groups").children].forEach((b, i) => { b.ariaPressed = String(groups[i] === group); });
  $("takeaway").textContent = group.takeaway;
  $("heatmap").style.setProperty("--span", 6 / group.ratings.length);
  $("heatmap").replaceChildren(
    make("thead", {},
      make("tr", { className: "source" }, make("td"), make("th", { scope: "colgroup", colSpan: group.ratings.length },
        make("strong", { textContent: group.scale }), ...(group.paper ? [make("a", { href: group.paper, textContent: group.cite })] : []))),
      make("tr", {}, make("td"), ...group.ratings.map(([name, meaning]) =>
      make("th", { scope: "col" }, make("strong", { textContent: name }), meaning)))),
    make("tbody", {}, ...rows.map(({ label, header }) => make("tr", {}, header, ...group.ratings.map(([name, , higher, lower]) => {
      const [r, stars] = correlations[label][name];
      const cell = make("td", {}, make("span", { className: "r", textContent: signed(r, 2).replace("0.", ".") }), make("small", { textContent: stars }),
        make("p", {}, ...meaningOf(label, r, stars, higher, lower)));
      cell.style.background = mix(r);
      return cell;
    })))));
}
$("groups").append(...groups.map((group) => {
  const button = make("button", { type: "button", textContent: group.name });
  button.addEventListener("click", () => showGroup(group));
  return button;
}));
showGroup(shown);

// Give the takeaway and each row the height of the tallest group's, so nothing moves when the group changes.
const heights = make("style");
document.head.append(heights);
let measured = 0;
function steady() {
  const width = $("correlations").clientWidth;
  if (!width || width === measured) return;     // its tab is closed, or nothing changed
  measured = width;
  heights.textContent = "";
  const current = shown, tallest = [];
  for (const group of groups) {
    showGroup(group);
    [$("takeaway"), ...$("heatmap").rows].forEach((e, i) => { tallest[i] = Math.max(tallest[i] || 0, e.getBoundingClientRect().height); });
  }
  const [takeaway, source, names, ...body] = tallest.map((h) => `{ min-height: ${Math.ceil(h)}px; }`);
  heights.textContent = [`#takeaway ${takeaway}`, `#heatmap thead tr:nth-child(1) ${source}`, `#heatmap thead tr:nth-child(2) ${names}`,
    ...body.map((h, i) => `#heatmap tbody tr:nth-child(${i + 1}) ${h}`)].join("\n");
  showGroup(current);
}
new ResizeObserver(steady).observe($("correlations"));
document.fonts.ready.then(() => { measured = 0; steady(); });

$("copy").addEventListener("click", async () => {
  await navigator.clipboard.writeText($("bibtex").textContent);
  $("copy").textContent = "Copied";
  setTimeout(() => { $("copy").textContent = "Copy BibTeX"; }, 2000);
});

$("show-abstract").addEventListener("click", () => {
  const open = $("abstract").hidden;
  $("abstract").hidden = !open;
  $("show-abstract").setAttribute("aria-expanded", String(open));
});

// ---- Tabs ----
const tabs = [...document.querySelectorAll("[role=tab]")];
function openTab(tab) {
  for (const t of tabs) {
    const open = t === tab;
    t.setAttribute("aria-selected", String(open));
    t.tabIndex = open ? 0 : -1;
    $(t.getAttribute("aria-controls")).hidden = !open;
  }
  if (tab !== tabs[0]) document.querySelector("video").pause();
}
tabs.forEach((tab, i) => {
  tab.addEventListener("click", () => openTab(tab));
  tab.addEventListener("keydown", (event) => {
    const move = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!move) return;
    const next = tabs[(i + move + tabs.length) % tabs.length];
    openTab(next);
    next.focus();
  });
});
// A link such as #explore opens that tab.
const linked = () => tabs.find((t) => `#${t.getAttribute("aria-controls")}` === location.hash);
if (linked()) openTab(linked());
addEventListener("hashchange", () => { if (linked()) openTab(linked()); });
