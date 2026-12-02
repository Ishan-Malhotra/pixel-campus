import type { Look } from './types';

export const LOOK_KEY = 'campus-look';

type Act = 'avatar' | 'close' | 'enter';

let cast: Look[] = [];
let onAct: (act: Act) => void = () => {};
let keysBound = false;

/** The look saved from a previous visit, or the first student. */
export function savedLook(list: Look[]): string {
  try {
    const saved = localStorage.getItem(LOOK_KEY);
    if (saved && list.some((c) => c.id === saved)) return saved;
  } catch { /* storage unavailable */ }
  return list[0]?.id ?? 'red';
}

/** The row the cursor is on. */
export function currentLook(): string {
  return document.querySelector('#avatar-list button.sel')?.getAttribute('data-look') ?? savedLook(cast);
}

export function setMenuAct(fn: (act: Act) => void) {
  onAct = fn;
}

/** Build the name list once. Later calls only move the cursor. */
export function mountLooks(list: Look[]) {
  cast = list;
  const box = document.getElementById('avatar-list');
  if (!box) return;
  if (!box.querySelector('button[data-look]')) {
    const back = box.querySelector('#avatar-back');
    const rows = list.map((c) => `
      <button type="button" data-look="${c.id}">
        <span class="cursor" aria-hidden="true">▶</span>
        <span>${c.name}</span>
      </button>`).join('');
    if (back) back.insertAdjacentHTML('beforebegin', rows);
    else box.innerHTML = rows;
    box.addEventListener('click', (ev) => {
      const id = (ev.target as HTMLElement).closest('button[data-look]')?.getAttribute('data-look');
      if (id) chooseLook(id);
    });
    document.getElementById('avatar-back')?.addEventListener('click', () => backToMenu());
    document.getElementById('game-menu')?.addEventListener('click', (ev) => {
      const act = (ev.target as HTMLElement).closest('button')?.getAttribute('data-act') as Act | null;
      if (!act) return;
      selectAct(act);
      onAct(act);
    });
    if (!keysBound) {
      keysBound = true;
      window.addEventListener('keydown', onMenuKey);
    }
  }
  chooseLook(savedLook(list));
}

export function chooseLook(id: string) {
  const buttons = [...document.querySelectorAll('#avatar-list button[data-look]')];
  if (!buttons.some((b) => b.getAttribute('data-look') === id)) return;
  for (const b of buttons) b.classList.toggle('sel', b.getAttribute('data-look') === id);
  try { localStorage.setItem(LOOK_KEY, id); } catch { /* storage unavailable */ }
  const look = cast.find((c) => c.id === id);
  const sprite = document.getElementById('avatar-sprite');
  const name = document.getElementById('avatar-name');
  if (sprite && look) sprite.style.backgroundImage = `url(${look.file})`;
  if (name && look) name.textContent = look.name;
}

/** The small option box. Title offers Enter; the game offers Close. */
export function openOptionMenu(mode: 'title' | 'play') {
  const menu = document.getElementById('game-menu');
  const second = document.getElementById('game-menu-second');
  if (!menu || !second) return;
  document.getElementById('avatar-panel')?.setAttribute('hidden', '');
  second.setAttribute('data-act', mode === 'title' ? 'enter' : 'close');
  const label = second.querySelector('span:last-child');
  if (label) label.textContent = mode === 'title' ? 'Enter' : 'Close';
  menu.hidden = false;
  selectAct(mode === 'title' ? 'enter' : 'avatar');
}

/** The avatar sheet. Left is the student, right is the list. */
export function openAvatar() {
  document.getElementById('game-menu')?.setAttribute('hidden', '');
  const panel = document.getElementById('avatar-panel');
  if (panel) panel.hidden = false;
  chooseLook(currentLook());
}

export function backToMenu() {
  const second = document.getElementById('game-menu-second');
  const mode = second?.getAttribute('data-act') === 'enter' ? 'title' : 'play';
  openOptionMenu(mode);
}

export function closeAllMenus() {
  document.getElementById('game-menu')?.setAttribute('hidden', '');
  document.getElementById('avatar-panel')?.setAttribute('hidden', '');
}

export function menusVisible(): boolean {
  const menu = document.getElementById('game-menu');
  const panel = document.getElementById('avatar-panel');
  return (!!menu && !menu.hidden) || (!!panel && !panel.hidden);
}

export function avatarPanelOpen(): boolean {
  const panel = document.getElementById('avatar-panel');
  return !!panel && !panel.hidden;
}

/** Enter on the option box runs that row. Enter on the avatar sheet goes back. */
export function handleMenuConfirm(): boolean {
  if (!menusVisible()) return false;
  if (avatarPanelOpen()) {
    backToMenu();
    return true;
  }
  const act = document.querySelector('#game-menu button.sel')?.getAttribute('data-act') as Act | null;
  if (act) onAct(act);
  return true;
}

function selectAct(act: string) {
  document.querySelectorAll('#game-menu button').forEach((b) => {
    b.classList.toggle('sel', b.getAttribute('data-act') === act);
  });
}

function onMenuKey(e: KeyboardEvent) {
  if (!menusVisible()) return;
  if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return;
  e.preventDefault();
  if (avatarPanelOpen()) stepLooks(e.key === 'ArrowUp' ? -1 : 1);
  else stepActs(e.key === 'ArrowUp' ? -1 : 1);
}

function stepLooks(dir: number) {
  const buttons = [...document.querySelectorAll('#avatar-list button[data-look]')];
  const i = buttons.findIndex((b) => b.classList.contains('sel'));
  const id = buttons[(i + dir + buttons.length) % buttons.length]?.getAttribute('data-look');
  if (id) chooseLook(id);
}

function stepActs(dir: number) {
  const buttons = [...document.querySelectorAll('#game-menu button')];
  const i = Math.max(0, buttons.findIndex((b) => b.classList.contains('sel')));
  const act = buttons[(i + dir + buttons.length) % buttons.length]?.getAttribute('data-act');
  if (act) selectAct(act);
}
