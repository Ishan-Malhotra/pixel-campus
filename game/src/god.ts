/** Map coordinates for the god editor.

Origin is the top-left of the map. x grows east, y grows south. One tile is 16 map pixels.
A box is x, y, w, h: the top-left corner and the size, in map pixels.
A shape is that same box (the outline's extent) plus the outline points, in order.
The tile line is the columns and rows that box touches.
Several selections can be kept at once. Each one is its own GOD line.
A shape adds a `shape x,y x,y …` line between the GOD line and the tile line.
*/

export const TILE = 16;

export interface Pt {
  x: number;
  y: number;
}

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
  /** Outline in map pixels, in order. Absent on a box. */
  points?: Pt[];
}

export type GodTool = 'box' | 'shape';

export function tileOf(px: number) {
  return Math.floor(px / TILE);
}

/** Every tile the pixel rectangle touches. */
export function tileRect(r: Rect) {
  const col = tileOf(r.x);
  const row = tileOf(r.y);
  const col1 = tileOf(r.x + r.w - 1);
  const row1 = tileOf(r.y + r.h - 1);
  return { col, row, w: col1 - col + 1, h: row1 - row + 1 };
}

export function normalize(x0: number, y0: number, x1: number, y1: number, mapW: number, mapH: number): Rect {
  let x = Math.min(x0, x1);
  let y = Math.min(y0, y1);
  let w = Math.abs(x1 - x0);
  let h = Math.abs(y1 - y0);
  x = Math.max(0, Math.min(mapW - 1, Math.round(x)));
  y = Math.max(0, Math.min(mapH - 1, Math.round(y)));
  w = Math.max(1, Math.round(w));
  h = Math.max(1, Math.round(h));
  if (x + w > mapW) w = mapW - x;
  if (y + h > mapH) h = mapH - y;
  return { x, y, w, h };
}

export function tileAt(px: number, py: number, mapW: number, mapH: number): Rect {
  const col = Math.max(0, Math.min(Math.floor(mapW / TILE) - 1, tileOf(px)));
  const row = Math.max(0, Math.min(Math.floor(mapH / TILE) - 1, tileOf(py)));
  return normalize(col * TILE, row * TILE, col * TILE + TILE, row * TILE + TILE, mapW, mapH);
}

/** Slide a selection without changing its size, keeping the box on the map. */
export function moveRect(r: Rect, dx: number, dy: number, mapW: number, mapH: number): Rect {
  const x = Math.max(0, Math.min(mapW - r.w, Math.round(r.x + dx)));
  const y = Math.max(0, Math.min(mapH - r.h, Math.round(r.y + dy)));
  const sx = x - r.x;
  const sy = y - r.y;
  const points = r.points?.map((p) => ({ x: p.x + sx, y: p.y + sy }));
  return { x, y, w: r.w, h: r.h, points };
}

/** True when the point is inside the box, or inside the outline when there is one. */
export function contains(r: Rect, x: number, y: number) {
  const pts = r.points;
  const shaped = !!pts && pts.length >= 3;
  const x1 = r.x + r.w;
  const y1 = r.y + r.h;
  if (x < r.x || y < r.y || (shaped ? x > x1 || y > y1 : x >= x1 || y >= y1)) return false;
  if (!shaped || !pts) return true;
  let inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const yi = pts[i].y;
    const yj = pts[j].y;
    if ((yi > y) !== (yj > y)) {
      const xCross = ((pts[j].x - pts[i].x) * (y - yi)) / (yj - yi) + pts[i].x;
      if (x < xCross) inside = !inside;
    }
  }
  return inside;
}

function perpDist(p: Pt, a: Pt, b: Pt) {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const len = Math.hypot(dx, dy);
  if (len === 0) return Math.hypot(p.x - a.x, p.y - a.y);
  return Math.abs(dy * p.x - dx * p.y + b.x * a.y - b.y * a.x) / len;
}

/** Ramer–Douglas–Peucker. Keeps the first and last point. */
export function simplify(points: Pt[], epsilon: number): Pt[] {
  if (points.length < 3) return points.map((p) => ({ x: p.x, y: p.y }));
  let max = 0;
  let idx = 0;
  const end = points.length - 1;
  for (let i = 1; i < end; i++) {
    const d = perpDist(points[i], points[0], points[end]);
    if (d > max) {
      max = d;
      idx = i;
    }
  }
  if (max > epsilon) {
    const left = simplify(points.slice(0, idx + 1), epsilon);
    const right = simplify(points.slice(idx), epsilon);
    return left.slice(0, -1).concat(right);
  }
  return [{ x: points[0].x, y: points[0].y }, { x: points[end].x, y: points[end].y }];
}

function dedupe(points: Pt[]) {
  const out: Pt[] = [];
  for (const p of points) {
    const last = out[out.length - 1];
    if (last && last.x === p.x && last.y === p.y) continue;
    out.push(p);
  }
  if (out.length >= 2) {
    const a = out[0];
    const b = out[out.length - 1];
    if (a.x === b.x && a.y === b.y) out.pop();
  }
  return out;
}

/** Live stroke: the box around the points so far, with those points kept. */
export function draftShape(points: Pt[], mapW: number, mapH: number): Rect {
  const first = points[0] ?? { x: 0, y: 0 };
  let minX = first.x;
  let minY = first.y;
  let maxX = first.x;
  let maxY = first.y;
  for (const p of points) {
    minX = Math.min(minX, p.x);
    minY = Math.min(minY, p.y);
    maxX = Math.max(maxX, p.x);
    maxY = Math.max(maxY, p.y);
  }
  const box = normalize(minX, minY, Math.max(minX + 1, maxX), Math.max(minY + 1, maxY), mapW, mapH);
  return { ...box, points: points.map((p) => ({ x: p.x, y: p.y })) };
}

function simplifyClosed(open: Pt[], epsilon: number) {
  if (open.length < 3) return open.map((p) => ({ x: p.x, y: p.y }));
  let far = 1;
  let best = -1;
  for (let i = 1; i < open.length; i++) {
    const d = Math.hypot(open[i].x - open[0].x, open[i].y - open[0].y);
    if (d > best) {
      best = d;
      far = i;
    }
  }
  const left = simplify(open.slice(0, far + 1), epsilon);
  const right = simplify([...open.slice(far), open[0]], epsilon);
  const merged = left.slice(0, -1).concat(right);
  if (merged.length >= 2) {
    const a = merged[0];
    const b = merged[merged.length - 1];
    if (a.x === b.x && a.y === b.y) merged.pop();
  }
  return merged;
}

/** Closed outline. Null when the stroke is too short to be a shape. */
export function finishShape(raw: Pt[], mapW: number, mapH: number, epsilon: number): Rect | null {
  const clamped = raw.map((p) => ({
    x: Math.max(0, Math.min(mapW - 1, Math.round(p.x))),
    y: Math.max(0, Math.min(mapH - 1, Math.round(p.y))),
  }));
  const open = dedupe(clamped);
  if (open.length < 3) return null;
  let eps = Math.max(1, epsilon);
  let pts = dedupe(simplifyClosed(open, eps));
  while (pts.length > 48 && eps < 4000) {
    eps *= 1.45;
    pts = dedupe(simplifyClosed(open, eps));
  }
  if (pts.length < 3) return null;
  return draftShape(pts, mapW, mapH);
}

/** Keep a shape's outline when its box is moved or resized from the number fields. */
export function refitShape(prev: Rect, next: Rect): Rect {
  if (!prev.points?.length) return next;
  const sx = prev.w > 0 ? next.w / prev.w : 1;
  const sy = prev.h > 0 ? next.h / prev.h : 1;
  const points = prev.points.map((p) => ({
    x: Math.round(next.x + (p.x - prev.x) * sx),
    y: Math.round(next.y + (p.y - prev.y) * sy),
  }));
  return { x: next.x, y: next.y, w: next.w, h: next.h, points };
}

/** One block per selection. `n` starts at 1. A shape adds its outline. */
export function formatGod(rects: Rect[]) {
  return rects.map((r, i) => {
    const t = tileRect(r);
    const lines = [`GOD ${i + 1} ${r.x} ${r.y} ${r.w} ${r.h}`];
    if (r.points && r.points.length >= 3) {
      lines.push(`shape ${r.points.map((p) => `${p.x},${p.y}`).join(' ')}`);
    }
    lines.push(`tile ${t.col} ${t.row} ${t.w} ${t.h}`);
    return lines.join('\n');
  }).join('\n');
}

/** Read every GOD line. Four numbers are x y w h. A fifth leading number is the selection index. */
export function parseGod(text: string): Rect[] {
  const out: Rect[] = [];
  for (const line of text.split('\n')) {
    const m = line.match(/GOD\s+(-?\d+(?:\s+-?\d+){3,4})/);
    if (!m) continue;
    const nums = m[1].split(/\s+/).map(Number);
    const [x, y, w, h] = nums.length >= 5 ? nums.slice(1) : nums;
    if (![x, y, w, h].every((n) => Number.isFinite(n)) || w < 1 || h < 1) continue;
    out.push({ x, y, w, h });
  }
  return out;
}

export interface GodPanel {
  rects: Rect[];
  active: number;
  tool: GodTool;
  painterOpen: boolean;
  setOpen(on: boolean): void;
  setCursor(x: number, y: number): void;
  setRects(rects: Rect[], active: number): void;
  setZoomLabel(text: string): void;
  setPainterOpen(on: boolean): void;
}

const GOD_POS_KEY = 'campus.godPanel';

/** Drag the coordinate box by its blank space. Buttons and fields stay put. */
function mountGodDrag(hud: HTMLElement, root: HTMLElement) {
  let placed = false;
  let drag: { dx: number; dy: number; pointer: number } | null = null;

  const apply = (left: number, top: number) => {
    const parent = hud.getBoundingClientRect();
    const w = root.offsetWidth;
    const h = root.offsetHeight;
    const x = Math.max(0, Math.min(Math.max(0, parent.width - w), left));
    const y = Math.max(0, Math.min(Math.max(0, parent.height - h), top));
    root.style.left = `${x}px`;
    root.style.top = `${y}px`;
    root.style.right = 'auto';
    root.style.bottom = 'auto';
    return { left: x, top: y };
  };

  const remember = (left: number, top: number) => {
    try {
      localStorage.setItem(GOD_POS_KEY, JSON.stringify({ left, top }));
    } catch {
      /* private mode: the box still moves for this visit */
    }
  };

  try {
    const raw = localStorage.getItem(GOD_POS_KEY);
    if (raw) {
      const pos = JSON.parse(raw) as { left?: number; top?: number };
      if (Number.isFinite(pos.left) && Number.isFinite(pos.top)) {
        placed = true;
        root.style.left = `${pos.left}px`;
        root.style.top = `${pos.top}px`;
        root.style.right = 'auto';
        root.style.bottom = 'auto';
      }
    }
  } catch {
    /* keep the corner */
  }

  const canDrag = (target: EventTarget | null) => {
    const el = target instanceof Element ? target : target instanceof Node ? target.parentElement : null;
    if (!el || !root.contains(el)) return false;
    return !!el.closest('#god-drag, #god > p');
  };

  root.addEventListener('pointerdown', (ev) => {
    if (ev.button !== 0 || !canDrag(ev.target)) return;
    const parent = hud.getBoundingClientRect();
    const rect = root.getBoundingClientRect();
    drag = { dx: ev.clientX - rect.left, dy: ev.clientY - rect.top, pointer: ev.pointerId };
    placed = true;
    apply(rect.left - parent.left, rect.top - parent.top);
    root.classList.add('dragging');
    try { root.setPointerCapture(ev.pointerId); } catch { /* the move still follows the pointer */ }
    ev.preventDefault();
  });

  const onMove = (ev: PointerEvent) => {
    if (!drag || ev.pointerId !== drag.pointer) return;
    const parent = hud.getBoundingClientRect();
    apply(ev.clientX - parent.left - drag.dx, ev.clientY - parent.top - drag.dy);
  };

  const endDrag = (ev: PointerEvent) => {
    if (!drag || ev.pointerId !== drag.pointer) return;
    drag = null;
    root.classList.remove('dragging');
    const parent = hud.getBoundingClientRect();
    const rect = root.getBoundingClientRect();
    remember(rect.left - parent.left, rect.top - parent.top);
  };
  // Follow the pointer even after it leaves the bar, so the box can be pulled off the tiles.
  window.addEventListener('pointermove', onMove);
  window.addEventListener('pointerup', endDrag);
  window.addEventListener('pointercancel', endDrag);

  const clamp = () => {
    if (!placed || root.hidden) return;
    const parent = hud.getBoundingClientRect();
    const rect = root.getBoundingClientRect();
    if (rect.width === 0) return;
    const next = apply(rect.left - parent.left, rect.top - parent.top);
    remember(next.left, next.top);
  };
  window.addEventListener('resize', clamp);
  root.addEventListener('god-shown', () => requestAnimationFrame(clamp));
}

export function mountGodPanel(
  hud: HTMLElement,
  hooks: {
    onShow: (r: Rect) => void;
    onChange: () => void;
    onZoom: (dir: number) => void;
    onPainter?: (on: boolean) => void;
  },
): GodPanel {
  const root = document.createElement('div');
  root.id = 'god';
  root.hidden = true;
  root.innerHTML = `
    <div id="god-drag">Coordinates</div>
    <div id="god-tools">
      <button type="button" id="god-tool-box" class="on" aria-pressed="true">Box</button>
      <button type="button" id="god-tool-shape" aria-pressed="false">Shape</button>
    </div>
    <p id="god-help">Drag to add a box. Drag inside one to move it. Scroll to zoom.</p>
    <p id="god-cursor">Cursor</p>
    <div id="god-zoomrow">
      <button type="button" id="god-out" aria-label="Zoom out">−</button>
      <span id="god-zoom">Zoom</span>
      <button type="button" id="god-in" aria-label="Zoom in">+</button>
    </div>
    <div id="god-list"></div>
    <label>x <input id="god-x" inputmode="numeric"></label>
    <label>y <input id="god-y" inputmode="numeric"></label>
    <label>w <input id="god-w" inputmode="numeric"></label>
    <label>h <input id="god-h" inputmode="numeric"></label>
    <p id="god-tile"></p>
    <div>
      <button type="button" id="god-copy">Copy</button>
      <button type="button" id="god-show">Show</button>
      <button type="button" id="god-remove">Remove</button>
      <button type="button" id="god-nab">NAB paint</button>
    </div>`;
  hud.append(root);
  mountGodDrag(hud, root);
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.id = 'god-btn';
  btn.textContent = 'God';
  hud.append(btn);

  const painter = document.createElement('div');
  painter.id = 'god-painter';
  painter.hidden = true;
  painter.innerHTML = `
    <div id="god-painter-bar">
      <span>NAB painter</span>
      <button type="button" id="god-painter-close">Close</button>
    </div>
    <iframe id="god-painter-frame" title="NAB structure painter" src="/nab/painter.html"></iframe>`;
  hud.append(painter);

  const field = (id: string) => root.querySelector(id) as HTMLInputElement;
  const panel: GodPanel = {
    rects: [],
    active: -1,
    tool: 'box',
    painterOpen: false,
    setOpen(on) {
      root.hidden = !on;
      btn.classList.toggle('on', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      if (!on) panel.setPainterOpen(false);
      else root.dispatchEvent(new Event('god-shown'));
    },
    setCursor(x, y) {
      root.querySelector('#god-cursor')!.textContent =
        `Cursor ${Math.round(x)}, ${Math.round(y)}  ·  tile ${tileOf(x)}, ${tileOf(y)}`;
    },
    setZoomLabel(text) {
      root.querySelector('#god-zoom')!.textContent = text;
    },
    setRects(rects, active) {
      panel.rects = rects;
      panel.active = active;
      paintList();
      paintFields();
    },
    setPainterOpen(on) {
      panel.painterOpen = on;
      painter.hidden = !on;
      root.classList.toggle('painter-open', on);
      hooks.onPainter?.(on);
    },
  };

  const paintFields = () => {
    const r = panel.rects[panel.active];
    const active = document.activeElement;
    const editing = active instanceof HTMLInputElement && root.contains(active);
    if (r && !editing) {
      field('#god-x').value = String(r.x);
      field('#god-y').value = String(r.y);
      field('#god-w').value = String(r.w);
      field('#god-h').value = String(r.h);
    }
    if (!r && !editing) {
      field('#god-x').value = '';
      field('#god-y').value = '';
      field('#god-w').value = '';
      field('#god-h').value = '';
    }
    const t = r ? tileRect(r) : null;
    const shaped = !!r?.points && r.points.length >= 3;
    root.querySelector('#god-tile')!.textContent = t
      ? `${shaped ? 'Shape' : 'Box'} ${panel.active + 1}${shaped ? `  ·  ${r!.points!.length} pts` : ''}  ·  tiles ${t.col}, ${t.row}  ·  ${t.w} × ${t.h}`
      : 'No selection yet';
  };

  const paintList = () => {
    const list = root.querySelector('#god-list')!;
    list.innerHTML = '';
    panel.rects.forEach((r, i) => {
      const row = document.createElement('button');
      row.type = 'button';
      row.className = i === panel.active ? 'on' : '';
      const kind = r.points && r.points.length >= 3 ? 'shape' : 'box';
      row.textContent = `${i + 1}  ${kind}  ${r.x}, ${r.y}  ${r.w}×${r.h}`;
      row.addEventListener('click', () => {
        panel.active = i;
        paintList();
        paintFields();
        hooks.onChange();
      });
      list.append(row);
    });
  };

  const read = (): Rect | null => {
    const parsed = parseGod(`GOD ${field('#god-x').value} ${field('#god-y').value} ${field('#god-w').value} ${field('#god-h').value}`);
    return parsed[0] ?? null;
  };

  const applyFields = (): Rect | null => {
    const r = read();
    if (!r) return null;
    const prev = panel.active >= 0 && panel.active < panel.rects.length ? panel.rects[panel.active] : undefined;
    const next = prev?.points?.length ? refitShape(prev, r) : r;
    if (prev) panel.rects[panel.active] = next;
    else {
      panel.rects.push(next);
      panel.active = panel.rects.length - 1;
    }
    paintList();
    paintFields();
    hooks.onChange();
    return next;
  };

  const help = root.querySelector('#god-help')!;
  const setTool = (tool: GodTool) => {
    panel.tool = tool;
    for (const id of ['box', 'shape'] as const) {
      const b = root.querySelector(`#god-tool-${id}`)!;
      b.classList.toggle('on', id === tool);
      b.setAttribute('aria-pressed', id === tool ? 'true' : 'false');
    }
    help.textContent = tool === 'shape'
      ? 'Drag to draw a shape. Drag inside one to move it. Scroll to zoom.'
      : 'Drag to add a box. Drag inside one to move it. Scroll to zoom.';
  };
  root.querySelector('#god-tool-box')!.addEventListener('click', () => setTool('box'));
  root.querySelector('#god-tool-shape')!.addEventListener('click', () => setTool('shape'));

  root.querySelector('#god-copy')!.addEventListener('click', async () => {
    applyFields();
    if (!panel.rects.length) return;
    const text = formatGod(panel.rects);
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const area = document.createElement('textarea');
      area.value = text;
      document.body.append(area);
      area.select();
      document.execCommand('copy');
      area.remove();
    }
    const copy = root.querySelector('#god-copy')!;
    copy.textContent = 'Copied';
    window.setTimeout(() => { copy.textContent = 'Copy'; }, 900);
  });
  root.querySelector('#god-show')!.addEventListener('click', () => {
    const r = applyFields();
    if (r) hooks.onShow(r);
  });
  root.querySelector('#god-remove')!.addEventListener('click', () => {
    if (panel.active < 0) return;
    panel.rects.splice(panel.active, 1);
    panel.active = Math.min(panel.active, panel.rects.length - 1);
    paintList();
    paintFields();
    hooks.onChange();
  });
  root.querySelector('#god-out')!.addEventListener('click', () => hooks.onZoom(-1));
  root.querySelector('#god-in')!.addEventListener('click', () => hooks.onZoom(1));
  root.querySelector('#god-nab')!.addEventListener('click', () => panel.setPainterOpen(true));
  painter.querySelector('#god-painter-close')!.addEventListener('click', () => panel.setPainterOpen(false));
  return panel;
}
