// The map on /knowledge. It reads the concepts from the table under it, which stays its text version.
// Every concept is a point of light: what is known well lights up the ground around it, a gap stays
// dark. A topic nobody asked about yet is a small dim dot. A line leads to what a topic builds on.
// Topics of two technologies that meet in practice are joined while one of them is looked at.

const map = document.querySelector(".map");
const canvas = map.querySelector("canvas");
const ctx = canvas.getContext("2d");
const card = map.querySelector(".map-card");
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

const LIGHT = { new: 0, weak: 0, learning: 0.05, strong: 0.105 }; // of one concept
const GLOW = 190; // how far the light reaches
const LINE = 74; // length of a line at rest
const NAME = 12.5; // px on the screen, whatever the zoom
const CLOSE = 0.8; // the zoom from which every concept may show its name
const CLOSER = 1.25; // the same for a topic not asked about yet
const NEAREST = 5;
const SLOP = 4; // px the pointer may move and still click

// Areas that lie side by side: 1 is the closest. The strong pairs are the ones whose technologies are
// most often tagged together in the questions of Stack Overflow (December 2026). Where those are few
// (Rust, Git, Security, System design), the pair is chosen by meaning.
const NEIGHBOURS = [
  ["Frontend", "JavaScript", 1], ["Web & HTTP", "Python", 0.7], ["Data & ML", "Python", 0.7],
  ["Web & HTTP", "Databases", 0.7], ["Web & HTTP", "JavaScript", 0.7], ["Web & HTTP", "Tools", 0.4],
  ["Databases", "Java", 0.4], ["Databases", "C#", 0.4], ["Databases", "Go", 0.3],
  ["Testing", "JavaScript", 0.3], ["Testing", "C#", 0.3], ["Testing", "Java", 0.3],
  ["Go", "Tools", 0.3], ["Git", "Tools", 0.3], ["Rust", "C++", 0.3], ["C++", "C#", 0.3],
  ["Security", "Web & HTTP", 0.3], ["System design", "Databases", 0.3], ["System design", "Tools", 0.3],
  ["System design", "Architecture", 0.3], ["Software design", "Architecture", 0.3],
  ["PHP", "Web & HTTP", 0.7], ["PHP", "Databases", 0.7], ["Kotlin", "Java", 0.7],
  ["Flutter", "Kotlin", 0.5], ["Flutter", "Swift", 0.3], ["C", "C++", 1], ["C", "Rust", 0.3],
  ["Unity", "C#", 1], ["Godot", "Unity", 0.7], ["Hardware", "C++", 0.7], ["Hardware", "C", 0.4],
  ["Hardware", "Python", 0.3], ["Blockchain", "JavaScript", 0.3], ["Blockchain", "Security", 0.3],
];

const nodes = [...document.querySelectorAll("tr[data-level]")].map((row) => ({
  row,
  id: row.id,
  name: row.cells[0].textContent,
  short: row.cells[0].textContent.replace(/^(.{36}).{4,}$/s, "$1…"), // on the map; the card has it all
  level: row.dataset.level,
  area: row.dataset.area,
  r: row.dataset.level === "new" ? 2 : 1.7 + 0.55 * Math.sqrt(Math.min(Number(row.dataset.answers), 9)),
  near: new Set(),
  ties: 0, // lines that end here
  x: 0, y: 0, vx: 0, vy: 0,
  lit: 1, // 0.25 when something else is looked at
  shown: 0, // of its name
  first: row.dataset.first,
}));
const byId = new Map(nodes.map((n) => [n.id, n]));
const links = []; // from what a topic builds on to the topic
const bridges = []; // between two technologies
const named = (ids) => ids.split(" ").filter(Boolean).map((id) => byId.get(id));
for (const b of nodes) {
  for (const a of named(b.row.dataset.after)) { links.push([a, b]); a.ties += 1; b.ties += 1; }
  for (const a of named(b.row.dataset.near)) if (!b.near.has(a)) {
    bridges.push([a, b]);
    a.near.add(b); b.near.add(a);
  }
}
for (const [a, b] of links) { a.near.add(b); b.near.add(a); }
// In the order they were first asked about: the lights come on in it.
[...nodes].sort((a, b) => (a.first < b.first ? -1 : 1))
  .forEach((n, i) => { n.turn = i / nodes.length; });
const areas = [...new Set(nodes.map((n) => n.area))].map((name) => {
  const own = nodes.filter((n) => n.area === name);
  return { name, title: own[0].row.dataset.areaName, nodes: own };
}).sort((a, b) => b.nodes.length - a.nodes.length || (a.name < b.name ? -1 : 1));

// --- Places. No randomness: the same answers always give the same map on the same screen.

const shape = Math.min(2.4, Math.max(0.6, canvas.clientWidth / (canvas.clientHeight || 1)));

const GOLDEN = Math.PI * (3 - Math.sqrt(5));
const called = new Map(areas.map((area) => [area.name, area]));
const beside = NEIGHBOURS.filter(([a, b]) => called.has(a) && called.has(b))
  .map(([a, b, how]) => [called.get(a), called.get(b), how]);
// About its radius. A single concept needs room for the name of its area too.
for (const area of areas) area.size = Math.max(100, 34 * Math.sqrt(area.nodes.length) + 20);

/** Places the areas alone, as circles: neighbours come together, the rest make room.
 *  Returns how far apart the neighbours stayed. */
function settle(start) {
  areas.forEach((area, i) => {
    const turn = (i * (start % 5 + 1) + start) * GOLDEN;
    area.x = 150 * Math.sqrt(i) * Math.cos(turn);
    area.y = 150 * Math.sqrt(i) * Math.sin(turn);
  });
  for (let i = 0; i < 300; i++) {
    for (const [a, b, how] of beside) {
      const dx = b.x - a.x, dy = b.y - a.y, far = Math.hypot(dx, dy) || 1;
      const pull = (far - a.size - b.size) / far * 0.12 * how;
      a.x += dx * pull; a.y += dy * pull; b.x -= dx * pull; b.y -= dy * pull;
    }
    // Early on the circles pass through each other, or one could stay locked behind a stranger.
    const firm = 0.05 + 0.2 * i / 300;
    for (const a of areas) {
      for (const b of areas) {
        if (a === b) continue;
        const dx = b.x - a.x || 0.1, dy = b.y - a.y, far = Math.hypot(dx, dy);
        const push = Math.max(0, a.size + b.size - far) / far * firm;
        a.x -= dx * push; a.y -= dy * push; b.x += dx * push; b.y += dy * push;
      }
      a.x *= 0.995; a.y *= 0.995 - 0.004 * (shape - 1);
    }
  }
  return beside.reduce((sum, [a, b, how]) =>
    sum + how * Math.max(0, Math.hypot(b.x - a.x, b.y - a.y) - a.size - b.size), 0);
}
let best = 0, least = Infinity;
for (let start = 0; start < 30; start++) {
  const apart = settle(start);
  if (apart < least - 1) { least = apart; best = start; }
}
settle(best);
areas.forEach((area, i) => {
  area.nodes.forEach((n, k) => {
    n.x = area.x + 30 * Math.sqrt(k) * Math.cos(k * GOLDEN + i);
    n.y = area.y + 30 * Math.sqrt(k) * Math.sin(k * GOLDEN + i);
  });
});

// Dozens of lines pulling one concept at once (a project of one file) would throw it further away
// with every step: together they pull no harder than eight.
const share = (n) => Math.min(1, 8 / n.ties);

function step(heat) {
  for (const area of areas) {
    area.x = area.nodes.reduce((sum, n) => sum + n.x, 0) / area.nodes.length;
    area.y = area.nodes.reduce((sum, n) => sum + n.y, 0) / area.nodes.length;
    for (const n of area.nodes) {
      n.vx += ((area.x - n.x) * 0.012 - n.x * 0.013 / shape) * heat;
      n.vy += ((area.y - n.y) * 0.012 - n.y * 0.013 * shape) * heat;
    }
  }
  for (const [a, b, how] of beside) {
    const dx = b.x - a.x, dy = b.y - a.y, far = Math.hypot(dx, dy) || 1;
    const pull = Math.max(0, far - a.size - b.size) / far * 0.03 * how * heat;
    for (const n of a.nodes) { n.vx += dx * pull; n.vy += dy * pull; }
    for (const n of b.nodes) { n.vx -= dx * pull; n.vy -= dy * pull; }
  }
  // Topics of two technologies turn towards each other, but each stays in its area.
  for (const [a, b] of bridges) {
    const dx = b.x - a.x, dy = b.y - a.y, far = Math.hypot(dx, dy) || 1;
    const pull = Math.max(0, far - 2 * LINE) / far * 0.004 * heat;
    a.vx += dx * pull; a.vy += dy * pull; b.vx -= dx * pull; b.vy -= dy * pull;
  }
  for (const [a, b] of links) {
    const dx = b.x - a.x, dy = b.y - a.y;
    const far = Math.hypot(dx, dy) || 1;
    const pull = (far - LINE) / far * 0.22 * heat;
    a.vx += dx * pull * share(a); a.vy += dy * pull * share(a);
    b.vx -= dx * pull * share(b); b.vy -= dy * pull * share(b);
  }
  for (let i = 0; i < nodes.length; i++) {
    const a = nodes[i];
    for (let j = i + 1; j < nodes.length; j++) {
      const b = nodes[j];
      const dx = b.x - a.x || 0.1, dy = b.y - a.y;
      const far = Math.max(100, dx * dx + dy * dy);
      if (far > 78000) continue;
      const push = (a.area === b.area ? 250 : 400) / far * heat;
      a.vx -= dx * push; a.vy -= dy * push;
      b.vx += dx * push; b.vy += dy * push;
    }
  }
  for (const n of nodes) {
    if (n === held) { n.vx = n.vy = 0; continue; }
    n.x += n.vx; n.y += n.vy;
    n.vx *= 0.6; n.vy *= 0.6;
  }
}

let held = null; // the concept under the finger
let heat = 0;
for (let i = 0; i < 500; i++) step(Math.max(0.03, 1 - i / 400));

let grown = calm ? 1 : 0; // the lights come on once, when the page opens
/** How far the light of one concept has come on, 0 to 1. */
const risen = (n) => Math.min(1, Math.max(0, (grown - n.turn * 0.7) / 0.3));

// --- The camera and the names.

let width = 0, height = 0;
const camera = { x: 0, y: 0, zoom: 1 };
const goal = { x: 0, y: 0, zoom: 1 };
let look = {};
let over = null, picked = null, wanted = "", level = "";

const screenX = (x) => (x - camera.x) * camera.zoom + width / 2;
const screenY = (y) => (y - camera.y) * camera.zoom + height / 2;
const worldX = (x) => (x - width / 2) / camera.zoom + camera.x;
const worldY = (y) => (y - height / 2) / camera.zoom + camera.y;

function fit(now) {
  const left = Math.min(...nodes.map((n) => n.x)), right = Math.max(...nodes.map((n) => n.x));
  const top = Math.min(...nodes.map((n) => n.y)), bottom = Math.max(...nodes.map((n) => n.y));
  goal.zoom = Math.min(1.7, (width - 2 * side()) / (right - left || 1),
    (height - Math.min(150, height * 0.28)) / (bottom - top || 1));
  goal.x = (left + right) / 2;
  goal.y = (top + bottom) / 2 - 10 / goal.zoom;
  if (now || calm) Object.assign(camera, goal);
  wake();
}

function zoomAt(factor, x = width / 2, y = height / 2) {
  const zoom = Math.min(5, Math.max(0.15, goal.zoom * factor));
  // The point under the cursor stays under it.
  const wx = (x - width / 2) / goal.zoom + goal.x, wy = (y - height / 2) / goal.zoom + goal.y;
  goal.x = wx - (x - width / 2) / zoom;
  goal.y = wy - (y - height / 2) / zoom;
  goal.zoom = zoom;
  wake();
}

function readLook() {
  const css = getComputedStyle(map);
  const v = (name) => css.getPropertyValue(name).trim();
  const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  look = {
    page: v("--page"), text: v("--text"), muted: v("--muted"), known: v("--accent"), gap: v("--gap"),
    font: css.fontFamily,
  };
  look.dark = rgb(look.page);
  look.lit = rgb(look.known);
}

const NAME_SIZE = () => `400 ${NAME}px ${look.font}`;
const AREA_SIZE = () => `400 ${width < 600 ? 12 : 13.5}px ${look.font}`;

/** Does the line from a to b pass through the box? Cut by each side in turn (Liang and Barsky). */
function crosses(ax, ay, bx, by, [left, top, right, bottom]) {
  let from = 0, to = 1;
  for (const [way, room] of [[ax - bx, ax - left], [bx - ax, right - ax],
    [ay - by, ay - top], [by - ay, bottom - ay]]) {
    if (way === 0 && room < 0) return false;
    if (way < 0) from = Math.max(from, room / way);
    if (way > 0) to = Math.min(to, room / way);
  }
  return from <= to;
}

/** Which names fit: the areas first, then what's worth repeating, then what has more answers.
 *  From afar only the areas are named. */
let placedFor = "";
function placeNames() {
  const z = camera.zoom;
  const key = `${z.toFixed(3)} ${width} ${heat > 0} ${over?.id} ${picked?.id} ${level} ${wanted}`;
  if (key === placedFor && !held) return;
  placedFor = key;
  const taken = nodes.map((n) => {
    const r = n.r * mark() + 3;
    return [n.x * z - r, n.y * z - r, n.x * z + r, n.y * z + r, n];
  });
  const free = (b, own, dim) => taken.every((t) => (own && t[4] === own) || (dim && t[4]?.level === "new" && dim(t[4]))
    || b[2] < t[0] || b[0] > t[2] || b[3] < t[1] || b[1] > t[3]);
  ctx.font = AREA_SIZE();
  // Seen as a whole, the map fades out at its sides (--side in the styles): no name reaches in there.
  const fade = Math.max(20, Math.min(48, width * 0.05));
  const ends = [Math.min(...nodes.map((n) => n.x)) * z, Math.max(...nodes.map((n) => n.x)) * z];
  const room = Math.max((ends[1] - ends[0]) / 2 + side(), width / 2) - fade, mid = (ends[0] + ends[1]) / 2;
  // The small ones first: a large area has more places for its name.
  for (const area of [...areas].sort((a, b) => a.nodes.length - b.nodes.length)) {
    const half = (area.wide ??= ctx.measureText(area.title).width) / 2 + 6;
    const x = area.nodes.reduce((sum, n) => sum + n.x, 0) / area.nodes.length * z;
    const top = Math.min(...area.nodes.map((n) => n.y)) * z - 14 - 12 * Math.min(1, z);
    const under = Math.max(...area.nodes.map((n) => n.y)) * z + 26;
    const level = area.nodes.reduce((sum, n) => sum + n.y, 0) / area.nodes.length * z + 4;
    const left = Math.min(...area.nodes.map((n) => n.x)) * z - half - 6;
    const right = Math.max(...area.nodes.map((n) => n.x)) * z + half + 6;
    // Right above or under the area; if that is taken, a little aside, then at its left or right.
    const spots = [0, -22, 22, -44, 44].flatMap((aside) => [0, 7, 14, 21, 28]
      .flatMap((far) => [[x + aside, top - far], [x + aside, under + far]]));
    spots.push([right, level], [left, level]);
    const onIt = [0, -16, 16, -32, 32, -48, 48].map((by) => [x, level + by]);
    for (const spot of [...spots, ...onIt]) {
      spot[0] = Math.max(mid - room + half, Math.min(mid + room - half, spot[0]));
    }
    const fits = (dim) => ([at, y]) => free([at - half, y - 13, at + half, y + 6], null, dim);
    // On a small screen a name may cover the dim dots of topics not asked about yet: of its own
    // area first, as over another one it would name that.
    const own = (n) => area.nodes.includes(n), any = () => true;
    const spot = spots.find(fits(null)) ?? [...spots, ...onIt].find(fits(own)) ?? [...onIt, ...spots].find(fits(any));
    area.at = spot ? [spot[0] / z, spot[1] / z] : null;
    if (spot) taken.push([spot[0] - half, spot[1] - 13, spot[0] + half, spot[1] + 6]);
  }
  ctx.font = NAME_SIZE();
  const center = over ?? picked;
  const lines = center ? [...links, ...[...center.near].map((n) => [center, n])] : links;
  const rank = { weak: 0, learning: 1, strong: 2, new: 3 };
  const first = (n) => (n === over || n === picked ? -2 : center?.near.has(n) ? -1 : 0);
  // A name never reaches past the edge of the whole map.
  const wall = side() - 6;
  const left = Math.min(...nodes.map((n) => n.x)) * z - wall;
  const right = Math.max(...nodes.map((n) => n.x)) * z + wall;
  const inTurn = (a, b) => first(a) - first(b) || rank[a.level] - rank[b.level] || b.r - a.r;
  for (const n of [...nodes].sort(inTurn)) {
    const wide = (n.wide ??= ctx.measureText(n.short).width);
    const r = n.r * mark() + (n === over || n === picked ? 11 : 7);
    const x = n.x * z, y = n.y * z;
    const asked = first(n) || ((level || wanted) && matches(n));
    const sides = z >= (n.level === "new" ? CLOSER : CLOSE) || asked
      ? [[x - wide / 2, y + r + 9], [x + r, y + 4], [x - r - wide, y + 4], [x - wide / 2, y - r]] : [];
    const fits = sides.map(([l, b]) => l > left && l + wide < right
      && free([l - 7, b - 13, l + wide + 7, b + 6], n));
    // Better where no line goes through it
    const clear = sides.findIndex(([l, b], i) => fits[i]
      && !lines.some(([p, q]) => crosses(p.x * z, p.y * z, q.x * z, q.y * z, [l, b - 10, l + wide, b + 3])));
    const side = clear < 0 ? fits.indexOf(true) : clear;
    const found = sides[side] ?? (first(n) === -2 ? sides[0] : null);
    if (n.side !== side) n.shown = Math.min(n.shown, 0.2);
    n.side = side;
    n.label = found && [found[0] - x, found[1] - y];
    if (found) taken.push([found[0] - 7, found[1] - 13, found[0] + wide + 7, found[1] + 6]);
  }
}

/** Marks grow slower than the map. */
const mark = () => Math.min(2, Math.max(0.75, camera.zoom ** 0.5));
/** Names keep their size on the screen, so the space for them at the sides does too. */
const side = () => Math.min(140, width * 0.16);

// --- Drawing. One loop, asleep while nothing moves.

/** A ring: worth repeating. A dot: learning. A bigger dot in its light: known well. */
function drawMark(n) {
  const r = n.r * mark() * (n.level === "strong" ? 1.15 : 1), x = screenX(n.x), y = screenY(n.y);
  ctx.globalAlpha = n.lit * risen(n) * (n.level === "new" ? 0.7 : 1);
  ctx.beginPath();
  if (n.level === "weak") {
    ctx.fillStyle = look.page; // the line ends at the ring
    ctx.arc(x, y, r + 0.9, 0, 7); ctx.fill();
    ctx.strokeStyle = look.gap;
    ctx.lineWidth = 1.2;
    ctx.stroke();
  } else {
    ctx.fillStyle = { new: look.muted, strong: look.text }[n.level] ?? look.known;
    ctx.arc(x, y, r, 0, 7); ctx.fill();
  }
  if (n === picked || n === over) {
    ctx.strokeStyle = look.text;
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.arc(x, y, r + 6, 0, 7); ctx.stroke();
  }
}

const matches = (n) => (!level || n.level === level)
  && (!wanted || `${n.name} ${n.row.dataset.areaName} ${n.row.dataset.words}`.toLowerCase().includes(wanted));

// The light has no sharp edges, so it is counted for cells of CELL pixels and stretched. Counted,
// not painted: many almost transparent layers on top of each other leave stains.
const CELL = 8;
const ground = document.createElement("canvas");
function drawGround() {
  const w = Math.ceil(width / CELL) + 1, h = Math.ceil(height / CELL) + 1;
  if (ground.width !== w || ground.height !== h) { ground.width = w; ground.height = h; }
  const light = new Float32Array(w * h);
  const reach = GLOW * camera.zoom;
  /** How strong the light is in every cell along one side. */
  const fall = (cells, at) => Float32Array.from({ length: cells },
    (_, i) => Math.exp(-4.2 * (((i + 0.5) * CELL - at) / reach) ** 2));
  for (const n of nodes) {
    const x = screenX(n.x), y = screenY(n.y);
    const power = LIGHT[n.level] * risen(n) * (0.35 + 0.65 * n.lit);
    if (!power || x < -reach || y < -reach || x > width + reach || y > height + reach) continue;
    const across = fall(w, x), down = fall(h, y);
    for (let row = 0, i = 0; row < h; row++) {
      const strong = power * down[row];
      for (let column = 0; column < w; column++) light[i++] += strong * across[column];
    }
  }
  const pen = ground.getContext("2d");
  const cells = pen.createImageData(w, h);
  for (let i = 0; i < light.length; i++) {
    const part = 1 - Math.exp(-light[i]);
    for (let c = 0; c < 3; c++) {
      cells.data[i * 4 + c] = look.dark[c] + (look.lit[c] - look.dark[c]) * part + 0.5;
    }
    cells.data[i * 4 + 3] = 255;
  }
  pen.putImageData(cells, 0, 0);
}

function draw() {
  const dpr = devicePixelRatio || 1;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  drawGround();
  ctx.globalAlpha = 1;
  ctx.drawImage(ground, 0, 0, ground.width * CELL, ground.height * CELL);
  const center = over ?? picked;
  const line = (a, b, seen, ink, part = 1) => {
    ctx.globalAlpha = seen;
    ctx.strokeStyle = ink;
    ctx.beginPath();
    ctx.moveTo(screenX(a.x), screenY(a.y));
    ctx.lineTo(screenX(a.x + (b.x - a.x) * part), screenY(a.y + (b.y - a.y) * part));
    ctx.stroke();
  };
  ctx.lineWidth = 0.75;
  for (const [a, b] of links) {
    const seen = a.level === "new" || b.level === "new" ? 0.3 : 0.55;
    line(a, b, seen * Math.min(a.lit, b.lit), look.muted, risen(b));
  }
  // All the lines between technologies at once would make a net of the map.
  if (center) for (const n of center.near) line(center, n, 0.8 * n.lit, look.text);
  nodes.forEach(drawMark);
  ctx.textAlign = "left";
  ctx.lineJoin = "round";
  const write = (text, x, y, ink, seen) => {
    ctx.globalAlpha = seen;
    ctx.fillStyle = ink;
    ctx.fillText(text, x, y);
  };
  ctx.font = NAME_SIZE();
  for (const n of nodes) {
    if (!n.label || n.shown < 0.02) continue;
    write(n.short, screenX(n.x) + n.label[0], screenY(n.y) + n.label[1],
      n === over || n === picked ? look.text : look.muted, n.shown * n.lit * risen(n));
  }
  ctx.font = AREA_SIZE();
  for (const area of areas) {
    if (!area.at) continue;
    const lit = Math.max(...area.nodes.map((n) => n.lit));
    // Close up, the name of an area waits at the edge until its last concept leaves.
    const y = Math.max(26, screenY(area.at[1]));
    const lowest = Math.max(...area.nodes.map((n) => screenY(n.y)));
    if (lowest < 40) continue;
    write(area.title, screenX(area.at[0]) - area.wide / 2, y, look.muted, lit * grown);
  }
  ctx.globalAlpha = 1;
}

let awake = false, before = 0;
function wake() {
  if (awake || !width) return;
  awake = true;
  before = performance.now();
  requestAnimationFrame(tick);
}

function tick(now) {
  const passed = Math.min(50, now - before);
  before = now;
  let moving = false;
  const ease = (from, to, ms, close) => {
    if (Math.abs(to - from) < close || calm) return to;
    moving = true;
    return from + (to - from) * (1 - Math.exp(-passed / ms));
  };
  if (grown < 1) {
    grown = Math.min(1, grown + passed / 1400);
    moving = true;
  }
  if (held || heat > 0.02) {
    heat = held ? 0.35 : heat * 0.94;
    step(heat);
    moving = true;
  } else {
    heat = 0;
  }
  camera.zoom = ease(camera.zoom, goal.zoom, 60, 0.0005);
  camera.x = ease(camera.x, goal.x, 60, 0.05);
  camera.y = ease(camera.y, goal.y, 60, 0.05);
  placeNames();
  const center = over ?? picked;
  for (const n of nodes) {
    const lit = (center ? n === center || center.near.has(n) : matches(n)) ? 1 : 0.25;
    n.lit = ease(n.lit, lit, 70, 0.01);
    n.shown = ease(n.shown, n.label ? 1 : 0, 80, 0.01);
  }
  draw();
  awake = moving;
  if (moving) requestAnimationFrame(tick);
}

// --- The card of one concept: its row of the table, and what stood in the same file.

function make(tag, text = "", name = "") {
  const it = document.createElement(tag);
  it.textContent = text;
  if (name) it.className = name;
  return it;
}

function pick(node, fly = false) {
  picked = node;
  card.hidden = !node;
  if (node) {
    const { cells } = node.row;
    const table = node.row.closest("table");
    const heads = table.rows[0].cells;
    const list = make("dl");
    for (const i of table.dataset.card.split(" ")) {
      if (!cells[i].textContent) continue;
      const value = make("dd");
      value.append(...[...cells[i].childNodes].map((c) => c.cloneNode(true)));
      list.append(make("dt", heads[i].textContent), value);
    }
    const mark = make("p", "", "level");
    // The same mark and words as on the button that filters by this level
    const same = map.querySelector(`[data-only="${node.level}"]`).childNodes;
    mark.append(...[...same].slice(0, 2).map((c) => c.cloneNode(true)));
    const close = make("button", "", "map-close");
    close.type = "button";
    close.setAttribute("aria-label", map.dataset.close);
    close.addEventListener("click", () => { pick(null); canvas.focus(); });
    card.replaceChildren(close, make("h2", node.name), mark, list);
    if (node.near.size) {
      const near = make("p", "", "map-near");
      for (const other of [...node.near].slice(0, NEAREST)) {
        const go = make("button", other.name);
        go.type = "button";
        go.addEventListener("click", () => pick(other, true));
        near.append(go);
      }
      card.append(make("p", map.dataset.near, "label"), near);
    }
    if (fly) {
      const z = goal.zoom = Math.max(goal.zoom, 1.5);
      // In the middle of the room beside the card, on a phone above it. A concept from the edge of
      // the map stands off the middle, so that its area fills the view and not the emptiness.
      const phone = width < 600;
      const right = phone ? 0 : width - card.offsetLeft, below = phone ? height - card.offsetTop : 0;
      const around = nodes.filter((n) => n.area === node.area || node.near.has(n));
      const middle = (key) => around.reduce((sum, n) => sum + n[key], 0) / around.length;
      const lean = (key, room) => Math.max(-room, Math.min(room, (middle(key) - node[key]) * z));
      goal.x = node.x + (lean("x", (width - right) * 0.2) + right / 2) / z;
      goal.y = node.y + (lean("y", (height - below) * 0.2) + below / 2) / z;
    }
  }
  wake();
}

// --- The pointer, the wheel and the keys.

function under(x, y) {
  let best = null, nearest = Infinity;
  for (const n of nodes) {
    const far = Math.hypot(screenX(n.x) - x, screenY(n.y) - y);
    if (far < n.r * mark() + 10 && far < nearest) [best, nearest] = [n, far];
  }
  return best;
}

const fingers = new Map();
let pressed = null, moved = 0;
canvas.addEventListener("pointerdown", (e) => {
  canvas.setPointerCapture(e.pointerId);
  fingers.set(e.pointerId, [e.offsetX, e.offsetY]);
  if (fingers.size > 1) { held = pressed = null; moved = SLOP; return; }
  pressed = under(e.offsetX, e.offsetY);
  moved = 0;
});
canvas.addEventListener("pointermove", (e) => {
  const from = fingers.get(e.pointerId);
  if (!from) {
    const found = under(e.offsetX, e.offsetY);
    if (found !== over) { over = found; canvas.style.cursor = found ? "pointer" : ""; wake(); }
    return;
  }
  const dx = e.offsetX - from[0], dy = e.offsetY - from[1];
  if (fingers.size === 2) {
    const other = [...fingers].find(([id]) => id !== e.pointerId)[1];
    const was = Math.hypot(from[0] - other[0], from[1] - other[1]);
    zoomAt(Math.hypot(e.offsetX - other[0], e.offsetY - other[1]) / (was || 1), ...other);
  } else {
    moved += Math.hypot(dx, dy);
    if (moved < SLOP) return;
    canvas.style.cursor = "grabbing";
    if (pressed) {
      held = pressed;
      held.x = worldX(e.offsetX);
      held.y = worldY(e.offsetY);
    } else {
      goal.x = camera.x -= dx / camera.zoom;
      goal.y = camera.y -= dy / camera.zoom;
    }
  }
  fingers.set(e.pointerId, [e.offsetX, e.offsetY]);
  wake();
});
for (const name of ["pointerup", "pointercancel"]) {
  canvas.addEventListener(name, (e) => {
    fingers.delete(e.pointerId);
    if (name === "pointerup" && moved < SLOP) pick(pressed);
    held = pressed = null;
    canvas.style.cursor = "";
    wake();
  });
}
canvas.addEventListener("pointerleave", () => { over = null; wake(); });
// The page scrolls past the map; after a click into it, or with Ctrl, the wheel zooms.
canvas.addEventListener("wheel", (e) => {
  if (!e.ctrlKey && document.activeElement !== canvas) return;
  e.preventDefault();
  zoomAt(Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0016)), e.offsetX, e.offsetY);
}, { passive: false });
canvas.addEventListener("dblclick", (e) => zoomAt(1.8, e.offsetX, e.offsetY));
canvas.addEventListener("keydown", (e) => {
  const far = 70 / camera.zoom;
  const act = {
    ArrowLeft: () => { goal.x -= far; }, ArrowRight: () => { goal.x += far; },
    ArrowUp: () => { goal.y -= far; }, ArrowDown: () => { goal.y += far; },
    "+": () => zoomAt(1.4), "=": () => zoomAt(1.4), "-": () => zoomAt(1 / 1.4), 0: () => fit(),
  }[e.key];
  if (!act || e.ctrlKey || e.metaKey) return;
  e.preventDefault();
  act();
  wake();
});
addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  if (picked) pick(null);
  else if (map.classList.contains("full")) full.click();
});

const full = map.querySelector("[data-act=full]");
const corners = full.querySelector("path");
const [wayIn, wayOut] = [corners.getAttribute("d"), "M6 2.5V6H2.5M13.5 6H10V2.5M10 13.5V10h3.5M2.5 10H6v3.5"];
const fullName = full.title;
map.querySelector(".map-tools").addEventListener("click", (e) => {
  const act = e.target.closest("button")?.dataset.act;
  if (act === "in") zoomAt(1.4);
  if (act === "out") zoomAt(1 / 1.4);
  if (act === "fit") fit();
  if (act === "full") {
    const open = map.classList.toggle("full");
    document.documentElement.classList.toggle("map-open", open);
    full.title = open ? map.dataset.small : fullName;
    full.setAttribute("aria-label", full.title);
    corners.setAttribute("d", open ? wayOut : wayIn);
    // Tab does not go to the page hidden behind the map.
    for (let it = map; it !== document.body; it = it.parentElement) {
      for (const other of it.parentElement.children) if (other !== it) other.inert = open;
    }
  }
});
for (const button of map.querySelectorAll("[data-only]")) {
  button.addEventListener("click", () => {
    level = level === button.dataset.only ? "" : button.dataset.only;
    for (const b of map.querySelectorAll("[data-only]")) {
      b.setAttribute("aria-pressed", String(b.dataset.only === level));
    }
    say();
    wake();
  });
}
// A name in the table under the map, or a link from the progress page, opens the card.
const show = (node) => {
  map.scrollIntoView({ block: "start" });
  pick(node, true);
};
const showLinked = () => {
  const linked = nodes.find((n) => n.id && n.id === location.hash.slice(1));
  if (linked) show(linked);
};
window.addEventListener("hashchange", showLinked);
for (const node of nodes) {
  const open = make("button", node.name);
  open.type = "button";
  open.addEventListener("click", () => {
    show(node);
    card.querySelector(".map-close").focus({ preventScroll: true });
  });
  node.row.cells[0].replaceChildren(open);
}
const search = map.querySelector("input");
const count = map.querySelector("output");
const say = () => {
  const found = wanted ? nodes.filter(matches).length : 0;
  count.textContent = !wanted ? "" : found ? count.dataset.found.replace("{n}", found) : count.dataset.none;
};
search.addEventListener("input", () => { wanted = search.value.trim().toLowerCase(); say(); wake(); });
search.addEventListener("keydown", (e) => {
  if (e.key !== "Enter" || !wanted) return;
  const found = nodes.filter(matches);
  if (found.length) pick(found[(found.indexOf(picked) + 1) % found.length], true); // again: the next one
});

new ResizeObserver(() => {
  const box = canvas.getBoundingClientRect();
  const first = !width;
  width = box.width;
  height = box.height;
  canvas.width = Math.round(width * devicePixelRatio);
  canvas.height = Math.round(height * devicePixelRatio);
  if (first) readLook();
  placedFor = "";
  fit(true);
  placeNames();
  draw(); // a resized canvas is empty until the next frame
  if (first) showLinked();
}).observe(canvas);
new MutationObserver(() => { readLook(); wake(); })
  .observe(document.documentElement, { attributeFilter: ["data-theme"] });
document.fonts.ready.then(() => {
  for (const it of [...nodes, ...areas]) delete it.wide;
  placedFor = "";
  wake();
});
