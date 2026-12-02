import Phaser from 'phaser';
import type { Look, MapMeta } from '../types';
import { closeAllMenus, handleMenuConfirm, menusVisible, mountLooks, openAvatar, openOptionMenu, setMenuAct } from '../titleCard';

const CARD_HOLD_MS = 2000;

export class BootScene extends Phaser.Scene {
  /** Earliest moment the card may be left. It stays up at least two seconds. */
  private readyAt = 0;
  private loaded = false;
  private entering = false;

  constructor() { super('boot'); }

  /** The title card is HTML (it has to play the gif). This fills its bar. */
  private setLoad(p: number) {
    const pct = Math.round(Math.min(1, Math.max(0, p)) * 100);
    const fill = document.getElementById('loading-fill');
    const bar = document.querySelector('.loading-bar');
    if (fill) fill.style.width = `${pct}%`;
    bar?.setAttribute('aria-valuenow', String(pct));
  }

  preload() {
    this.readyAt = performance.now() + CARD_HOLD_MS;
    // The four big files are most of the wait. The prop strips in create() are the rest.
    this.load.on('progress', (p: number) => this.setLoad(p * 0.72));
    this.load.tilemapTiledJSON('map', 'maps/main.json');
    this.load.json('meta', 'maps/main.meta.json');
    this.load.image('campus', 'tiles/campus.png');
    this.load.json('cast', 'sprites/cast.json');
    this.load.json('npcs', 'sprites/npcs.json');
  }

  create() {
    this.load.off('progress');
    this.setLoad(0.72);
    // second pass: the animated prop strips listed in the map meta
    const meta = this.cache.json.get('meta') as MapMeta;
    const cast = this.cache.json.get('cast') as Look[];
    for (const look of cast) {
      this.load.spritesheet(look.id, look.file, { frameWidth: 32, frameHeight: 32 });
    }
    for (const [key, a] of Object.entries(meta.anims ?? {})) {
      this.load.spritesheet(`anim_${key}`, `props/${key}.png`, { frameWidth: a.w, frameHeight: a.h });
    }
    this.load.on('progress', (p: number) => this.setLoad(0.72 + p * 0.28));
    this.load.once('complete', () => {
      this.setLoad(1);
      this.loaded = true;
      this.offerEnter();
    });
    this.load.start();
  }

  /** Enter shows up only after the files are in and the card has had its two seconds. */
  private offerEnter() {
    if (!this.loaded || this.entering) return;
    const wait = this.readyAt - performance.now();
    if (wait > 0) {
      window.setTimeout(() => this.offerEnter(), wait);
      return;
    }
    const btn = document.getElementById('loading-enter');
    if (!btn || !btn.hidden) return;
    const cast = this.cache.json.get('cast') as Look[];
    mountLooks(cast);
    setMenuAct((act) => {
      if (act === 'enter') this.enter();
      else if (act === 'avatar') openAvatar();
    });
    openOptionMenu('title');
    document.getElementById('loading')?.classList.add('ready');
    btn.hidden = false;
    btn.addEventListener('click', () => this.enter());
    window.addEventListener('keydown', this.onKey);
    btn.focus();
  }

  private onKey = (e: KeyboardEvent) => {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    e.preventDefault();
    if (menusVisible()) {
      handleMenuConfirm();
      return;
    }
    this.enter();
  };

  /** The world scene, and so the map, starts only from this. */
  private enter() {
    if (!this.loaded || this.entering || performance.now() < this.readyAt) return;
    this.entering = true;
    closeAllMenus();
    window.removeEventListener('keydown', this.onKey);
    const btn = document.getElementById('loading-enter') as HTMLButtonElement | null;
    if (btn) btn.disabled = true;
    this.scene.start('world');
  }
}
