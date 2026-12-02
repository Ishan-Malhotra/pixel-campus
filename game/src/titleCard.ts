import type { Look } from './types';

export const LOOK_KEY = 'campus-look';

/** The look saved from the title card, or the first student. */
export function savedLook(cast: Look[]): string {
  try {
    const saved = localStorage.getItem(LOOK_KEY);
    if (saved && cast.some((c) => c.id === saved)) return saved;
  } catch { /* storage unavailable */ }
  return cast[0]?.id ?? 'red';
}

/** Build the Pokémon-style list once. Later calls only move the cursor. */
export function mountLooks(cast: Look[]) {
  const box = document.getElementById('loading-looks');
  if (!box) return;
  const chosen = savedLook(cast);
  if (!box.childElementCount) {
    box.innerHTML = cast.map((c) => `
      <button type="button" data-look="${c.id}">
        <span class="cursor" aria-hidden="true">▶</span>
        <i style="background-image:url(${c.file})"></i>
        <span>${c.name}</span>
      </button>`).join('');
    box.addEventListener('click', (ev) => {
      const id = (ev.target as HTMLElement).closest('button')?.getAttribute('data-look');
      if (id) chooseLook(id);
    });
    if (!keysBound) {
      keysBound = true;
      window.addEventListener('keydown', onMenuKey);
    }
  }
  chooseLook(chosen);
}

/** The row the cursor is on. */
export function currentLook(): string {
  return document.querySelector('#loading-looks button.sel')?.getAttribute('data-look') ?? 'red';
}

export function chooseLook(id: string) {
  const buttons = [...document.querySelectorAll('#loading-looks button')];
  if (!buttons.some((b) => b.getAttribute('data-look') === id)) return;
  for (const b of buttons) b.classList.toggle('sel', b.getAttribute('data-look') === id);
  try { localStorage.setItem(LOOK_KEY, id); } catch { /* storage unavailable */ }
  buttons.find((b) => b.classList.contains('sel'))?.scrollIntoView({ block: 'nearest' });
}

let keysBound = false;

function menuOpen(): boolean {
  const card = document.getElementById('loading');
  const menu = document.getElementById('loading-menu');
  return !!card && !card.classList.contains('done') && !!menu && !menu.hidden;
}

function onMenuKey(e: KeyboardEvent) {
  if (!menuOpen()) return;
  if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return;
  e.preventDefault();
  const buttons = [...document.querySelectorAll('#loading-looks button')];
  const i = buttons.findIndex((b) => b.classList.contains('sel'));
  const next = buttons[(i + (e.key === 'ArrowUp' ? -1 : 1) + buttons.length) % buttons.length];
  const id = next?.getAttribute('data-look');
  if (id) chooseLook(id);
}

/** Show the look list. The bar hides once the card is ready. */
export function revealLooks() {
  const menu = document.getElementById('loading-menu');
  if (menu) menu.hidden = false;
  document.getElementById('loading')?.classList.add('ready');
}
