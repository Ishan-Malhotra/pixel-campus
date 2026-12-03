/** Map coordinates for the god editor.

Origin is the top-left of the map. x grows east, y grows south. One tile is 16 map pixels.
A region is x, y, w, h: the top-left corner and the size, in map pixels.
The tile line is the columns and rows that rectangle touches.
Several rectangles can be selected at once. Each one is its own GOD line.
*/

export const TILE = 16;

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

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

/** Slide a rectangle without changing its size, keeping it on the map. */
export function moveRect(r: Rect, dx: number, dy: number, mapW: number, mapH: number): Rect {
  const x = Math.max(0, Math.min(mapW - r.w, Math.round(r.x + dx)));
  const y = Math.max(0, Math.min(mapH - r.h, Math.round(r.y + dy)));
  return { x, y, w: r.w, h: r.h };
}

/** One block per rectangle. `n` is which selection it is, starting at 1. */
export function formatGod(rects: Rect[]) {
  return rects.map((r, i) => {
    const t = tileRect(r);
    return `GOD ${i + 1} ${r.x} ${r.y} ${r.w} ${r.h}\ntile ${t.col} ${t.row} ${t.w} ${t.h}`;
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
  painterOpen: boolean;
  setOpen(on: boolean): void;
  setCursor(x: number, y: number): void;
  setRects(rects: Rect[], active: number): void;
  setZoomLabel(text: string): void;
  setPainterOpen(on: boolean): void;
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
    <p>Drag to add a box. Drag inside a box to move it. Scroll to zoom out.</p>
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
    painterOpen: false,
    setOpen(on) {
      root.hidden = !on;
      btn.classList.toggle('on', on);
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      if (!on) panel.setPainterOpen(false);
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
    root.querySelector('#god-tile')!.textContent = t
      ? `Box ${panel.active + 1}  ·  tiles ${t.col}, ${t.row}  ·  ${t.w} × ${t.h}`
      : 'No selection yet';
  };

  const paintList = () => {
    const list = root.querySelector('#god-list')!;
    list.innerHTML = '';
    panel.rects.forEach((r, i) => {
      const row = document.createElement('button');
      row.type = 'button';
      row.className = i === panel.active ? 'on' : '';
      row.textContent = `${i + 1}   ${r.x}, ${r.y}   ${r.w}×${r.h}`;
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
    if (panel.active >= 0 && panel.active < panel.rects.length) panel.rects[panel.active] = r;
    else {
      panel.rects.push(r);
      panel.active = panel.rects.length - 1;
    }
    paintList();
    paintFields();
    hooks.onChange();
    return r;
  };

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
