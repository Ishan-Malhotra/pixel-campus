import Phaser from 'phaser';
import type { Look, MapMeta, NpcRoute, Zone } from '../types';
import { avatarPanelOpen, backToMenu, closeAllMenus, currentLook, handleMenuConfirm, menusVisible, mountLooks, openAvatar, openOptionMenu, savedLook, setMenuAct } from '../titleCard';
import { pixelZoom } from '../view';
import { contains, draftShape, finishShape, mountGodPanel, moveRect, normalize, tileAt, type GodPanel, type Rect } from '../god';

const DIRS = ['down', 'left', 'right', 'up'] as const;
type Dir = (typeof DIRS)[number];
const SPEED = { walk: 64, run: 104, bike: 144 }; // px/s (16 px tiles)

type Walker = {
  sprite: Phaser.GameObjects.Sprite;
  route: NpcRoute;
  x: number;
  y: number;
  sign: 1 | -1;
  wait: number;
  dir: Dir;
};

export class WorldScene extends Phaser.Scene {
  private w!: MapMeta;
  private player!: Phaser.GameObjects.Sprite;
  private blocked!: Uint8Array;
  private keys!: Record<string, Phaser.Input.Keyboard.Key>;
  private dir: Dir = 'up';
  private onBike = false;
  private zoneName = '';
  private bannerTimer?: number;
  private radarRoot!: HTMLElement;
  private radarDisc!: HTMLElement;
  private radarImg!: HTMLImageElement;
  private radarN!: HTMLElement;
  private radarArrow!: SVGElement;
  private radarPin!: HTMLElement;
  private radarHint!: HTMLElement;
  private flyBtn!: HTMLButtonElement;
  /** the big map is open; north stays up either way */
  private mapOpen = false;
  /** world point at the middle of the big circle */
  private lookAt = { x: 0, y: 0 };
  /** how many tiles fit across the big circle; smaller means closer */
  private openTiles = 40;
  private dragging = false;
  private dragMoved = false;
  private dragLast = { x: 0, y: 0 };
  private dragOrigin = { x: 0, y: 0 };
  /** half-size picture, loaded in the background so the big circle stays sharp */
  private sharpReady = false;
  /** where Fly will land, already snapped to a spot the player can stand */
  private dest: { x: number; y: number } | null = null;
  /** the player's exact position; the sprite and the camera are drawn at it snapped to whole screen pixels */
  private pos = { x: 0, y: 0 };
  private zoom = 1;
  private cast: Look[] = [];
  /** which student sheet the player is wearing */
  private look = 'red';
  /** the title card is up again, for the look menu; the world waits */
  private menuOpen = false;
  /** coordinate picker: boxes, and freehand shapes */
  private godOn = false;
  private godPanel!: GodPanel;
  private godInk?: Phaser.GameObjects.Graphics;
  private godDrag: {
    x: number;
    y: number;
    mode: 'new' | 'move' | 'shape';
    index: number;
    origin: Rect;
    points: { x: number; y: number }[];
  } | null = null;
  /** the opening fade has finished, so Enter may bring the card back */
  private cardAway = false;
  private walkers: Walker[] = [];
  /** the canal current. It stays on the first frame until Shiv Ganga is on screen. */
  private canal: { sprite: Phaser.GameObjects.Sprite; key: string }[] = [];
  private canalOn = false;

  constructor() { super('world'); }

  create() {
    this.w = this.cache.json.get('meta') as MapMeta;
    const w = this.w;

    // static ground: Tiled-format tilemap (buildings, rotunda, hedges, paths are all baked into tiles)
    const map = this.make.tilemap({ key: 'map' });
    const tileset = map.addTilesetImage('campus', 'campus')!;
    map.createLayer('ground', tileset, 0, 0)!.setDepth(-1);
    // tiles painted on the Tiled 'above' layer (tree canopies, roof edges) draw over the player
    if (map.getLayerIndex('above') !== null) map.createLayer('above', tileset, 0, 0)!.setDepth(1e6);

    // living world: flags wave, palms and trees sway, tall grass moves, flowers shimmer.
    // Upright props are depth-sorted by their base y (walk behind them); ground overlays sit just above the tiles.
    for (const [key, a] of Object.entries(w.anims ?? {})) {
      this.anims.create({
        key: `anim_${key}`,
        frames: this.anims.generateFrameNumbers(`anim_${key}`, { start: 0, end: a.frames - 1 }),
        frameRate: a.fps,
        repeat: key === 'rustle' ? 0 : -1,
      });
    }
    for (const p of w.animProps ?? []) {
      const key = `anim_${p.k}`;
      const s = this.add.sprite(p.x, p.y, `anim_${p.k}`, 0).setOrigin(0).setDepth(p.depth);
      if (p.k.startsWith('canal')) {
        this.canal.push({ sprite: s, key });
      } else {
        s.play({ key, startFrame: Math.floor(Math.random() * w.anims[p.k].frames) });
      }
    }

    // collision grid (8 px cells)
    const col = w.collision;
    this.blocked = new Uint8Array(col.w * col.h);
    for (let i = 0; i < col.data.length; i++) this.blocked[i] = col.data.charCodeAt(i) === 49 ? 1 : 0;

    // player. Each look is the same 32×32 sheet (walk row, then bike row).
    this.cast = this.cache.json.get('cast') as Look[];
    this.look = savedLook(this.cast);
    this.player = this.add.sprite(w.spawn.x, w.spawn.y, this.look, 9).setOrigin(0.5, 30 / 32);
    for (const look of this.cast) {
      for (const [row, mode] of [[0, 'walk'], [1, 'bike']] as const) {
        DIRS.forEach((d, i) => {
          const b = row * 12 + i * 3;
          this.anims.create({
            key: `${look.id}-${mode}-${d}`,
            frames: this.anims.generateFrameNumbers(look.id, { frames: [b + 1, b, b + 2, b] }),
            frameRate: mode === 'bike' ? 10 : 8,
            repeat: -1,
          });
        });
      }
    }

    // camera: no startFollow. It is centred on the player in update(), after the move, using the same snapped
    // position as the sprite, so player and ground can never be a pixel apart (that 1 px wobble was the jitter).
    this.pos = { x: w.spawn.x, y: w.spawn.y };
    const cam = this.cameras.main;
    cam.setBounds(0, 0, w.width, w.height);
    // place() already snaps everything to whole screen pixels; the camera's own rounding (to whole MAP pixels)
    // would pull the ground up to 3 screen px away from the player at zoom 4
    cam.setRoundPixels(false);
    const applyZoom = (z: number) => {
      if (this.godOn) return;
      this.zoom = z;
      cam.setZoom(z);
      this.place();
    };
    applyZoom(pixelZoom());
    this.game.events.on('pixelzoom', applyZoom);
    this.events.once('shutdown', () => this.game.events.off('pixelzoom', applyZoom));

    const kb = this.input.keyboard!;
    this.keys = kb.addKeys('W,A,S,D,UP,DOWN,LEFT,RIGHT,SHIFT,B,SPACE,M,ESC,C,ENTER') as Record<string, Phaser.Input.Keyboard.Key>;
    // raw keydown events so even very short taps register
    kb.on('keydown-B', () => { if (!this.mapOpen && !this.menuOpen) this.toggleBike(); });
    kb.on('keydown-C', () => { if (!this.mapOpen) this.toggleMenu(); });
    kb.on('keydown-SPACE', () => { if (!this.mapOpen && !this.menuOpen) this.toggleBike(); });
    kb.on('keydown-ENTER', () => { if (!this.typing()) this.onMenuKey(); });
    setMenuAct((act) => {
      if (act === 'avatar') openAvatar();
      else this.closeMenu();
    });
    kb.on('keydown-M', () => {
      if (this.menuOpen) return;
      if (this.mapOpen) this.closeMap();
      else this.radarRoot.classList.toggle('hidden');
    });
    kb.on('keydown-G', () => {
      if (this.typing() || this.menuOpen || this.mapOpen) return;
      this.toggleGod();
    });
    kb.on('keydown-ESC', () => {
      if (this.typing()) return;
      if (avatarPanelOpen()) backToMenu();
      else if (this.menuOpen) this.closeMenu();
      else if (this.mapOpen) this.closeMap();
      else if (this.godOn && this.godPanel.painterOpen) this.godPanel.setPainterOpen(false);
      else if (this.godOn) this.toggleGod();
    });
    const dropGod = (ev: KeyboardEvent) => {
      if (this.typing() || !this.godOn || this.menuOpen || this.godPanel.painterOpen) return;
      ev.preventDefault();
      this.removeActiveGod();
    };
    kb.on('keydown-BACKSPACE', dropGod);
    kb.on('keydown-DELETE', dropGod);

    this.setupHud();
    this.input.on('pointerdown', (p: Phaser.Input.Pointer) => this.onGodDown(p));
    this.input.on('pointermove', (p: Phaser.Input.Pointer) => this.onGodMove(p));
    this.input.on('pointerup', (p: Phaser.Input.Pointer) => this.onGodUp(p));
    this.input.on('wheel', (_p: Phaser.Input.Pointer, _over: unknown, _dx: number, dy: number) => {
      if (!this.godOn || this.menuOpen || this.mapOpen || this.typing() || this.godPanel.painterOpen) return;
      this.nudgeGodZoom(dy > 0 ? -1 : 1);
    });
    this.spawnWalkers();
    this.showBanner('BITS Pilani — Clock Tower');
    mountLooks(this.cast);
    // The map is on screen. Fade the card. Menu is a small box, not this card.
    const loading = document.getElementById('loading');
    if (loading) {
      loading.classList.add('done');
      window.setTimeout(() => { this.cardAway = true; }, 450);
    } else {
      this.cardAway = true;
    }
  }

  private toggleBike() {
    this.onBike = !this.onBike;
    this.player.anims.stop();
    this.player.setFrame((this.onBike ? 12 : 0) + DIRS.indexOf(this.dir) * 3);
  }

  private isBlocked(x: number, y: number) {
    const c = this.w.collision;
    const cx = Math.floor(x / c.cell), cy = Math.floor(y / c.cell);
    if (cx < 0 || cy < 0 || cx >= c.w || cy >= c.h) return true;
    return this.blocked[cy * c.w + cx] === 1;
  }

  private typing() {
    const el = document.activeElement;
    return el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement;
  }

  private toggleGod() {
    this.godOn = !this.godOn;
    this.godDrag = null;
    this.godPanel.setOpen(this.godOn);
    if (!this.godOn) {
      this.zoom = pixelZoom();
      this.cameras.main.setZoom(this.zoom);
      this.place();
    }
    this.godPanel.setZoomLabel(this.godZoomLabel());
    this.drawGod();
  }

  /** Zoom that fits the whole map in the window. */
  private godFitZoom() {
    const cam = this.cameras.main;
    return Math.min(cam.width / this.w.width, cam.height / this.w.height) * 0.96;
  }

  private godZoomLabel() {
    if (this.zoom <= this.godFitZoom() * 1.08) return 'Whole map';
    const shown = Math.round(this.zoom * 100) / 100;
    return `${shown}×`;
  }

  /** dir above 0 moves closer. The closest stop is the normal walking zoom. */
  private nudgeGodZoom(dir: number) {
    if (!this.godOn || !dir) return;
    const next = this.zoom * (dir > 0 ? 1.25 : 0.8);
    this.zoom = Math.min(pixelZoom(), Math.max(this.godFitZoom(), next));
    this.cameras.main.setZoom(this.zoom);
    this.place();
    this.drawGod();
    this.godPanel.setZoomLabel(this.godZoomLabel());
  }

  private worldPoint(p: Phaser.Input.Pointer) {
    const pt = this.cameras.main.getWorldPoint(p.x, p.y);
    return {
      x: Math.max(0, Math.min(this.w.width - 1, pt.x)),
      y: Math.max(0, Math.min(this.w.height - 1, pt.y)),
    };
  }

  /** Topmost selection that contains the point, or -1. */
  private hitGod(x: number, y: number) {
    const rects = this.godPanel.rects;
    for (let i = rects.length - 1; i >= 0; i--) {
      if (contains(rects[i], x, y)) return i;
    }
    return -1;
  }

  private onGodDown(p: Phaser.Input.Pointer) {
    if (!this.godOn || this.menuOpen || this.mapOpen || this.godPanel.painterOpen) return;
    const pt = this.worldPoint(p);
    const hit = this.hitGod(pt.x, pt.y);
    if (hit >= 0) {
      const origin = this.godPanel.rects[hit];
      this.godPanel.setRects(this.godPanel.rects, hit);
      this.godDrag = {
        x: pt.x,
        y: pt.y,
        mode: 'move',
        index: hit,
        origin: { ...origin, points: origin.points?.map((q) => ({ ...q })) },
        points: [],
      };
    } else if (this.godPanel.tool === 'shape') {
      this.godDrag = {
        x: pt.x,
        y: pt.y,
        mode: 'shape',
        index: -1,
        origin: { x: 0, y: 0, w: 0, h: 0 },
        points: [{ x: Math.round(pt.x), y: Math.round(pt.y) }],
      };
    } else {
      this.godDrag = {
        x: pt.x,
        y: pt.y,
        mode: 'new',
        index: -1,
        origin: { x: 0, y: 0, w: 0, h: 0 },
        points: [],
      };
    }
    this.drawGod();
  }

  private onGodMove(p: Phaser.Input.Pointer) {
    if (!this.godOn || this.menuOpen || this.mapOpen || this.godPanel.painterOpen) return;
    const pt = this.worldPoint(p);
    this.godPanel.setCursor(pt.x, pt.y);
    const drag = this.godDrag;
    if (!drag) return;
    if (drag.mode === 'move') {
      const moved = moveRect(drag.origin, pt.x - drag.x, pt.y - drag.y, this.w.width, this.w.height);
      const rects = this.godPanel.rects.slice();
      rects[drag.index] = moved;
      this.godPanel.setRects(rects, drag.index);
    } else if (drag.mode === 'shape') {
      const min = Math.max(6, 8 / this.zoom);
      const x = Math.round(pt.x);
      const y = Math.round(pt.y);
      const last = drag.points[drag.points.length - 1];
      if (!last || Math.hypot(x - last.x, y - last.y) >= min) drag.points.push({ x, y });
      const live = drag.points.slice();
      const tip = live[live.length - 1];
      if (!tip || tip.x !== x || tip.y !== y) live.push({ x, y });
      const shape = draftShape(live, this.w.width, this.w.height);
      const rects = this.godPanel.rects.slice();
      if (drag.index < 0) {
        rects.push(shape);
        drag.index = rects.length - 1;
      } else {
        rects[drag.index] = shape;
      }
      this.godPanel.setRects(rects, drag.index);
    } else {
      const rect = normalize(drag.x, drag.y, pt.x, pt.y, this.w.width, this.w.height);
      const rects = this.godPanel.rects.slice();
      if (drag.index < 0) {
        rects.push(rect);
        drag.index = rects.length - 1;
      } else {
        rects[drag.index] = rect;
      }
      this.godPanel.setRects(rects, drag.index);
    }
    this.drawGod();
  }

  private onGodUp(p: Phaser.Input.Pointer) {
    const drag = this.godDrag;
    if (!drag) return;
    this.godDrag = null;
    const pt = this.worldPoint(p);
    // A closed outline ends on its start, so the path length decides, not the gap between the ends.
    let dragged = Math.hypot((pt.x - drag.x) * this.zoom, (pt.y - drag.y) * this.zoom) > 4;
    if (drag.mode === 'shape' && drag.points.length > 1) dragged = true;
    if (drag.mode === 'shape') {
      const rects = this.godPanel.rects.slice();
      if (!dragged) {
        if (drag.index >= 0) rects.splice(drag.index, 1);
        rects.push(tileAt(pt.x, pt.y, this.w.width, this.w.height));
        this.godPanel.setRects(rects, rects.length - 1);
      } else {
        const end = { x: Math.round(pt.x), y: Math.round(pt.y) };
        const last = drag.points[drag.points.length - 1];
        if (!last || last.x !== end.x || last.y !== end.y) drag.points.push(end);
        const done = finishShape(drag.points, this.w.width, this.w.height, Math.max(4, 6 / this.zoom));
        if (drag.index < 0) {
          rects.push(done ?? tileAt(pt.x, pt.y, this.w.width, this.w.height));
          this.godPanel.setRects(rects, rects.length - 1);
        } else if (done) {
          rects[drag.index] = done;
          this.godPanel.setRects(rects, drag.index);
        } else {
          const box = draftShape(drag.points, this.w.width, this.w.height);
          rects[drag.index] = { x: box.x, y: box.y, w: box.w, h: box.h };
          this.godPanel.setRects(rects, drag.index);
        }
      }
      this.drawGod();
      return;
    }
    if (drag.mode === 'new' && !dragged) {
      const rects = this.godPanel.rects.slice();
      if (drag.index >= 0) rects.pop();
      const tile = tileAt(pt.x, pt.y, this.w.width, this.w.height);
      rects.push(tile);
      this.godPanel.setRects(rects, rects.length - 1);
    }
    this.drawGod();
  }

  private removeActiveGod() {
    const i = this.godPanel.active;
    if (i < 0) return;
    const rects = this.godPanel.rects.slice();
    rects.splice(i, 1);
    this.godPanel.setRects(rects, Math.min(i, rects.length - 1));
    this.drawGod();
  }

  private drawGod() {
    if (!this.godInk) this.godInk = this.add.graphics().setDepth(2_000_000);
    const g = this.godInk;
    g.clear();
    if (!this.godOn) return;
    const rects = this.godPanel.rects;
    const edge = Math.min(48, Math.max(2, (2 * (window.devicePixelRatio || 1)) / this.zoom));
    const drawing = this.godDrag?.mode === 'shape' ? this.godDrag.index : -1;
    for (let i = 0; i < rects.length; i++) {
      const r = rects[i];
      const on = i === this.godPanel.active;
      const fill = on ? 0.38 : 0.16;
      const stroke = on ? 0x303048 : 0x686880;
      const pts = r.points;
      if (pts && pts.length >= 2) {
        const close = i !== drawing && pts.length >= 3;
        if (close) {
          g.fillStyle(0xf8d030, fill);
          g.fillPoints(pts, true);
        }
        g.lineStyle(edge, stroke, 1);
        g.strokePoints(pts, close);
      } else {
        g.fillStyle(0xf8d030, fill);
        g.fillRect(r.x, r.y, r.w, r.h);
        g.lineStyle(edge, stroke, 1);
        g.strokeRect(r.x, r.y, r.w, r.h);
      }
    }
  }

  /** Centre the view on a rectangle, zooming out when the box is bigger than the screen. */
  private showGod(r: Rect) {
    const cam = this.cameras.main;
    const fit = Math.min(cam.width / (r.w * 1.3), cam.height / (r.h * 1.3));
    this.zoom = Math.min(pixelZoom(), Math.max(this.godFitZoom(), fit));
    cam.setZoom(this.zoom);
    const spot = this.landingSpot(r.x + r.w / 2, r.y + r.h / 2);
    if (spot) {
      this.pos.x = spot.x;
      this.pos.y = spot.y;
      this.player.anims.stop();
      this.player.setFrame(this.frameFor(this.onBike, this.dir));
      this.updateZone();
    }
    this.place();
    this.godPanel.setZoomLabel(this.godZoomLabel());
    this.drawGod();
  }

  /** feet hitbox: 10 x 5 px just above the feet anchor. Walkers always use the walking box. */
  private canStand(x: number, y: number, bike = this.onBike) {
    const hw = bike ? 6 : 5;
    return !(
      this.isBlocked(x - hw, y - 5) || this.isBlocked(x + hw, y - 5) ||
      this.isBlocked(x - hw, y) || this.isBlocked(x + hw, y)
    );
  }

  /**
   * Another person is in the way. The box is the standing body (12 px wide, 12 px tall
   * up from the feet), not just the toes, so you stop against the sprite.
   * `self` is the one who is moving, so they do not block themselves. A body they
   * already overlap does not count, so they can step back out.
   */
  private personInWay(x: number, y: number, hw: number, self: 'player' | Walker) {
    const cx = self === 'player' ? this.pos.x : self.x;
    const cy = self === 'player' ? this.pos.y : self.y;
    const overlaps = (ox: number, oy: number, ohw: number, atx: number, aty: number) =>
      atx - hw < ox + ohw && atx + hw > ox - ohw && aty - 12 < oy && aty > oy - 12;
    const blocks = (ox: number, oy: number, ohw: number) =>
      overlaps(ox, oy, ohw, x, y) && !overlaps(ox, oy, ohw, cx, cy);
    if (self !== 'player' && blocks(this.pos.x, this.pos.y, 6)) return true;
    for (const n of this.walkers) {
      if (n === self) continue;
      if (blocks(n.x, n.y, 6)) return true;
    }
    return false;
  }

  update(_t: number, dtMs: number) {
    if (this.menuOpen) return;
    const dt = Math.min(dtMs, 50) / 1000;
    this.updateWalkers(dt);
    if (this.mapOpen) {
      this.updateRadar();
      return;
    }
    if (this.typing()) return;
    const k = this.keys;
    let vx = 0, vy = 0;
    if (k.LEFT.isDown || k.A.isDown) vx -= 1;
    if (k.RIGHT.isDown || k.D.isDown) vx += 1;
    if (k.UP.isDown || k.W.isDown) vy -= 1;
    if (k.DOWN.isDown || k.S.isDown) vy += 1;

    const mode = this.onBike ? 'bike' : 'walk';
    if (vx || vy) {
      // face the most recently relevant axis; prefer horizontal when both are held
      this.dir = vx < 0 ? 'left' : vx > 0 ? 'right' : vy < 0 ? 'up' : 'down';
      const len = Math.hypot(vx, vy);
      const sp = this.onBike ? SPEED.bike : k.SHIFT.isDown ? SPEED.run : SPEED.walk;
      const dx = (vx / len) * sp * dt, dy = (vy / len) * sp * dt;
      const p = this.pos, x0 = p.x, y0 = p.y;
      if (this.canStand(p.x + dx, p.y) && !this.personInWay(p.x + dx, p.y, 6, 'player')) p.x += dx;
      if (this.canStand(p.x, p.y + dy) && !this.personInWay(p.x, p.y + dy, 6, 'player')) p.y += dy;
      // the legs keep pace with the ground actually covered: full speed when free, slower when sliding along a
      // wall, standing still when pushing straight into one
      const moved = Math.hypot(p.x - x0, p.y - y0) / (sp * dt);
      if (moved < 0.05) {
        this.player.anims.stop();
        this.player.setFrame((this.onBike ? 12 : 0) + DIRS.indexOf(this.dir) * 3);
      } else {
        this.player.anims.play(`${this.look}-${mode}-${this.dir}`, true);
        this.player.anims.timeScale = (!this.onBike && k.SHIFT.isDown ? 1.6 : 1) * moved;
      }
    } else {
      this.player.anims.stop();
      this.player.setFrame((this.onBike ? 12 : 0) + DIRS.indexOf(this.dir) * 3);
    }
    this.place();
    if (vx || vy) this.maybeRustle();
    this.updateZone();
    this.updateCanal();
    this.updateRadar();
  }

  /** draw the player and centre the camera at the exact position snapped to whole screen pixels (1 / zoom map px) */
  private place() {
    const z = this.zoom, x = Math.round(this.pos.x * z) / z, y = Math.round(this.pos.y * z) / z;
    this.player.setPosition(x, y).setDepth(y);
    for (const n of this.walkers) this.placeWalker(n);
    this.cameras.main.centerOn(x, y);
    const c = this.cameras.main;
    c.setScroll(Math.round(c.scrollX * z) / z, Math.round(c.scrollY * z) / z);
  }

  private lastRustle = { x: -999, y: -999 };

  /** Emerald-style: grass blades flick around the feet when stepping through tall grass */
  private maybeRustle() {
    const { x, y } = this.player;
    if (Math.abs(x - this.lastRustle.x) + Math.abs(y - this.lastRustle.y) < 12) return;
    const inGrass = (this.w.tallgrass ?? []).some(([x0, y0, x1, y1]) => x >= x0 && x <= x1 && y >= y0 && y <= y1);
    if (!inGrass) return;
    this.lastRustle = { x, y };
    const r = this.add.sprite(x - 9, y - 10, 'anim_rustle', 0).setOrigin(0).setDepth(y + 1);
    r.play('anim_rustle');
    r.once('animationcomplete', () => r.destroy());
  }

  private zoneAt(x: number, y: number): Zone | null {
    let best: Zone | null = null;
    for (const z of this.w.zones) {
      if (x < z.x || y < z.y || x > z.x + z.w || y > z.y + z.h) continue;
      if (!best || z.p < best.p || (z.p === best.p && z.w * z.h < best.w * best.h)) best = z;
    }
    return best;
  }

  private updateZone() {
    const { x, y } = this.player;
    const name = this.zoneAt(x, y)?.name ?? '';
    if (name && name !== this.zoneName) this.showBanner(name);
    this.zoneName = name;
  }

  /** the current plays only while the canal is inside the main camera */
  private updateCanal() {
    const view = this.cameras.main.worldView;
    const here = this.canal.some((c) => {
      const b = c.sprite.getBounds();
      return b.right > view.x && b.x < view.right && b.bottom > view.y && b.y < view.bottom;
    });
    if (here === this.canalOn) return;
    this.canalOn = here;
    for (const c of this.canal) {
      if (here) c.sprite.play(c.key);
      else { c.sprite.stop(); c.sprite.setFrame(0); }
    }
  }

  private setupHud() {
    const hud = document.getElementById('hud')!;
    hud.innerHTML = `
      <div id="banner" class="gba-box"></div>
      <div id="minimap">
        <div class="radar-disc" id="radar-disc">
          <div id="radar-spin"><img id="radar-img" src="maps/minimap.png" alt="" /></div>
          <div class="radar-shade"></div>
          <b id="radar-n">N</b>
          <svg id="radar-pin" viewBox="0 0 24 36" hidden aria-hidden="true">
            <path d="M12 1.6C6.2 1.6 1.8 6 1.8 11.7 1.8 19.2 12 34.2 12 34.2s10.2-15 10.2-22.5C22.2 6 17.8 1.6 12 1.6z" />
            <circle cx="12" cy="11.6" r="3.3" />
          </svg>
          <svg id="radar-arrow" viewBox="0 0 32 32" aria-hidden="true">
            <path d="M16 3 L28 28 L16 21.5 L4 28 Z" />
          </svg>
        </div>
        <div id="radar-actions">
          <button type="button" id="radar-out" aria-label="Zoom out">−</button>
          <button type="button" id="radar-in" aria-label="Zoom in">+</button>
          <span id="radar-hint">Drag to look · click a spot</span>
          <button type="button" id="radar-fly" disabled>Fly</button>
          <button type="button" id="radar-close">Close</button>
        </div>
      </div>
      <button type="button" id="menu-btn">Menu</button>
      <div id="help" class="gba-box">Arrows/WASD move · Shift run · B bike · Enter menu · G god</div>`;
    this.godPanel = mountGodPanel(hud, {
      onShow: (r) => this.showGod(r),
      onChange: () => this.drawGod(),
      onZoom: (dir) => this.nudgeGodZoom(dir),
    });
    this.godPanel.setZoomLabel(this.godZoomLabel());
    document.getElementById('god-btn')!.addEventListener('click', () => this.toggleGod());
    document.getElementById('menu-btn')!.addEventListener('click', () => this.toggleMenu());
    this.radarRoot = document.getElementById('minimap')!;
    this.radarDisc = document.getElementById('radar-disc')!;
    this.radarImg = document.getElementById('radar-img') as HTMLImageElement;
    this.radarN = document.getElementById('radar-n')!;
    this.radarArrow = document.getElementById('radar-arrow') as unknown as SVGElement;
    this.radarPin = document.getElementById('radar-pin')!;
    this.radarHint = document.getElementById('radar-hint')!;
    this.flyBtn = document.getElementById('radar-fly') as HTMLButtonElement;
    this.radarRoot.addEventListener('click', (ev) => this.onMapClick(ev));
    this.radarDisc.addEventListener('pointerdown', (ev) => this.onMapPointerDown(ev));
    this.radarDisc.addEventListener('pointermove', (ev) => this.onMapPointerMove(ev));
    this.radarDisc.addEventListener('pointerup', (ev) => this.onMapPointerUp(ev));
    this.radarDisc.addEventListener('pointercancel', () => { this.dragging = false; this.radarDisc.classList.remove('dragging'); });
    this.radarDisc.addEventListener('wheel', (ev) => {
      if (!this.mapOpen) return;
      ev.preventDefault();
      this.zoomMap(-ev.deltaY / 180);
    }, { passive: false });
    const pre = new Image();
    pre.onload = () => {
      this.sharpReady = true;
      if (this.mapOpen) this.applyMapPicture();
    };
    pre.src = 'maps/radar.png';
  }

  /** the corner uses the small picture; the big circle uses the half-size one */
  private applyMapPicture() {
    const file = this.mapOpen && this.sharpReady ? 'maps/radar.png' : 'maps/minimap.png';
    if (!this.radarImg.src.endsWith(file)) this.radarImg.src = file;
  }

  /**
   * North stays up. The corner circle follows you. The big one is zoomed in on
   * where you are, and you drag it to look further. The arrow turns to face you.
   */
  private updateRadar() {
    const disc = this.radarDisc.clientWidth;
    if (disc < 2) return;
    const img = this.radarImg;
    const tiles = this.mapOpen ? this.openTiles : 52;
    const scale = disc / (tiles * 16);
    const cx = this.mapOpen ? this.lookAt.x : this.pos.x;
    const cy = this.mapOpen ? this.lookAt.y : this.pos.y;
    const left = disc / 2 - cx * scale;
    const top = disc / 2 - cy * scale;
    img.style.width = `${this.w.width * scale}px`;
    img.style.height = `${this.w.height * scale}px`;
    img.style.left = `${left}px`;
    img.style.top = `${top}px`;

    const face = { up: 0, right: 90, down: 180, left: -90 }[this.dir];
    this.radarArrow.style.left = `${left + this.pos.x * scale}px`;
    this.radarArrow.style.top = `${top + this.pos.y * scale}px`;
    this.radarArrow.style.transform = `translate(-50%, -50%) rotate(${face}deg)`;

    this.radarN.style.left = `${disc / 2}px`;
    this.radarN.style.top = this.mapOpen ? '22px' : '14px';

    if (this.dest && this.mapOpen) {
      this.radarPin.hidden = false;
      this.radarPin.style.left = `${left + this.dest.x * scale}px`;
      this.radarPin.style.top = `${top + this.dest.y * scale}px`;
    } else {
      this.radarPin.hidden = true;
    }
  }

  private onMapClick(ev: MouseEvent) {
    const t = ev.target as HTMLElement;
    if (t.closest('#radar-fly')) { this.flyToPin(); return; }
    if (t.closest('#radar-close')) { this.closeMap(); return; }
    if (t.closest('#radar-in')) { this.zoomMap(1); return; }
    if (t.closest('#radar-out')) { this.zoomMap(-1); return; }
    if (!this.mapOpen) { this.openMap(); return; }
    // a click on the circle is handled as a pin on pointerup, so a drag does not also drop one
    if (!t.closest('#radar-disc')) this.closeMap();
  }

  private onMapPointerDown(ev: PointerEvent) {
    if (!this.mapOpen) return;
    this.dragging = true;
    this.dragMoved = false;
    this.dragOrigin = { x: ev.clientX, y: ev.clientY };
    this.dragLast = { x: ev.clientX, y: ev.clientY };
    this.radarDisc.classList.add('dragging');
    this.radarDisc.setPointerCapture(ev.pointerId);
  }

  private onMapPointerMove(ev: PointerEvent) {
    if (!this.dragging) return;
    const dx = ev.clientX - this.dragLast.x;
    const dy = ev.clientY - this.dragLast.y;
    const ox = ev.clientX - this.dragOrigin.x;
    const oy = ev.clientY - this.dragOrigin.y;
    if (ox * ox + oy * oy > 16) this.dragMoved = true;
    const scale = this.radarImg.clientWidth / this.w.width;
    if (scale > 0 && this.dragMoved) {
      this.lookAt.x -= dx / scale;
      this.lookAt.y -= dy / scale;
      this.clampLook();
      this.updateRadar();
    }
    this.dragLast = { x: ev.clientX, y: ev.clientY };
  }

  private onMapPointerUp(ev: PointerEvent) {
    if (!this.dragging) return;
    this.dragging = false;
    this.radarDisc.classList.remove('dragging');
    if (!this.dragMoved) this.pickSpot(ev);
  }

  /** dir above 0 moves closer */
  private zoomMap(dir: number) {
    if (!dir) return;
    this.openTiles = Math.min(150, Math.max(22, this.openTiles * Math.exp(-dir * 0.32)));
    this.updateRadar();
  }

  private clampLook() {
    this.lookAt.x = Math.min(this.w.width, Math.max(0, this.lookAt.x));
    this.lookAt.y = Math.min(this.w.height, Math.max(0, this.lookAt.y));
  }

  private openMap() {
    this.mapOpen = true;
    this.dest = null;
    this.openTiles = 40;
    this.lookAt = { x: this.pos.x, y: this.pos.y };
    this.flyBtn.disabled = true;
    this.radarHint.textContent = 'Drag to look · click a spot';
    this.radarRoot.classList.remove('hidden');
    this.radarRoot.classList.add('open');
    this.applyMapPicture();
    this.updateRadar();
    this.player.anims.stop();
    this.player.setFrame((this.onBike ? 12 : 0) + DIRS.indexOf(this.dir) * 3);
  }

  private closeMap() {
    this.mapOpen = false;
    this.dest = null;
    this.dragging = false;
    this.flyBtn.disabled = true;
    this.radarHint.textContent = 'Drag to look · click a spot';
    this.radarRoot.classList.remove('open');
    this.radarDisc.classList.remove('dragging');
    this.applyMapPicture();
    this.updateRadar();
  }

  /** open ground, and not on top of a student */
  private canLand(x: number, y: number) {
    return this.canStand(x, y) && !this.personInWay(x, y, 6, 'player');
  }

  /** a standable point at or near the click, so Fly never drops you inside a wall or a student */
  private landingSpot(x: number, y: number): { x: number; y: number } | null {
    if (this.canLand(x, y)) return { x, y };
    const step = this.w.collision.cell;
    const maxR = 24 * 16;
    for (let r = step; r <= maxR; r += step) {
      for (let dx = -r; dx <= r; dx += step) {
        for (const dy of [-r, r]) {
          if (this.canLand(x + dx, y + dy)) return { x: x + dx, y: y + dy };
        }
      }
      for (let dy = -r + step; dy <= r - step; dy += step) {
        for (const dx of [-r, r]) {
          if (this.canLand(x + dx, y + dy)) return { x: x + dx, y: y + dy };
        }
      }
    }
    return null;
  }

  private pickSpot(ev: MouseEvent) {
    const rect = this.radarDisc.getBoundingClientRect();
    const lx = ev.clientX - rect.left;
    const ly = ev.clientY - rect.top;
    const radius = rect.width / 2;
    if ((lx - radius) ** 2 + (ly - radius) ** 2 > radius ** 2) return;
    const scale = this.radarImg.clientWidth / this.w.width;
    const x = (lx - parseFloat(this.radarImg.style.left)) / scale;
    const y = (ly - parseFloat(this.radarImg.style.top)) / scale;
    if (x < 0 || y < 0 || x > this.w.width || y > this.w.height) return;
    const spot = this.landingSpot(x, y);
    if (!spot) {
      this.radarHint.textContent = "Can't land there";
      return;
    }
    this.dest = spot;
    this.flyBtn.disabled = false;
    const name = this.zoneAt(spot.x, spot.y)?.name;
    this.radarHint.textContent = name || 'Fly here';
    this.updateRadar();
  }

  private flyToPin() {
    if (!this.dest) return;
    this.pos.x = this.dest.x;
    this.pos.y = this.dest.y;
    this.player.anims.stop();
    this.player.setFrame((this.onBike ? 12 : 0) + DIRS.indexOf(this.dir) * 3);
    this.place();
    this.updateZone();
    this.closeMap();
  }

  private frameFor(bike: boolean, dir: Dir) {
    return (bike ? 12 : 0) + DIRS.indexOf(dir) * 3;
  }

  private setLook(id: string) {
    if (!this.cast.some((c) => c.id === id)) return;
    this.look = id;
    try { localStorage.setItem('campus-look', id); } catch { /* storage unavailable */ }
    const moving = this.player.anims.isPlaying;
    this.player.setTexture(id, this.frameFor(this.onBike, this.dir));
    if (moving) this.player.anims.play(`${id}-${this.onBike ? 'bike' : 'walk'}-${this.dir}`, true);
    this.markLook();
  }

  private markLook() { /* the cursor lives on the title card */ }

  /** Enter opens the option box, or runs the row the cursor is on. */
  private onMenuKey() {
    if (this.menuOpen || menusVisible()) {
      handleMenuConfirm();
      return;
    }
    if (this.cardAway && !this.mapOpen) this.openMenu();
  }

  private toggleMenu() {
    if (this.menuOpen) this.closeMenu();
    else {
      if (this.mapOpen) this.closeMap();
      this.openMenu();
    }
  }

  /** A small option box on the map. Avatar is one row. The title card stays hidden. */
  private openMenu() {
    if (this.menuOpen || !this.cardAway) return;
    this.menuOpen = true;
    mountLooks(this.cast);
    openOptionMenu('play');
    this.player.anims.stop();
    this.player.setFrame(this.frameFor(this.onBike, this.dir));
    (document.activeElement as HTMLElement | null)?.blur();
  }

  /** Wear the cursor's student and put the boxes away. */
  private closeMenu() {
    if (!this.menuOpen) return;
    this.setLook(currentLook());
    this.menuOpen = false;
    closeAllMenus();
  }

  /** Students already on the paths. They walk a straight line and turn at each end. */
  private spawnWalkers() {
    const routes = this.cache.json.get('npcs') as NpcRoute[];
    for (const route of routes) {
      if (!this.cast.some((c) => c.id === route.look)) continue;
      const sign: 1 | -1 = route.fromEnd ? -1 : 1;
      const x = sign > 0 ? route.x0 : route.x1;
      const y = sign > 0 ? route.y0 : route.y1;
      if (!this.canStand(x, y, false)) continue;
      const dx = sign * (route.x1 - route.x0);
      const dy = sign * (route.y1 - route.y0);
      const dir: Dir = Math.abs(dx) >= Math.abs(dy) ? (dx > 0 ? 'right' : 'left') : (dy > 0 ? 'down' : 'up');
      const sprite = this.add.sprite(x, y, route.look, this.frameFor(false, dir)).setOrigin(0.5, 30 / 32);
      const walker: Walker = { sprite, route, x, y, sign, wait: (route.speed % 5) * 0.2, dir };
      this.walkers.push(walker);
      this.placeWalker(walker);
    }
  }

  private updateWalkers(dt: number) {
    for (const n of this.walkers) {
      if (n.wait > 0) {
        n.wait -= dt;
        n.sprite.anims.stop();
        n.sprite.setFrame(this.frameFor(false, n.dir));
        this.placeWalker(n);
        continue;
      }
      const r = n.route;
      const tx = n.sign > 0 ? r.x1 : r.x0;
      const ty = n.sign > 0 ? r.y1 : r.y0;
      const dx = tx - n.x, dy = ty - n.y;
      const dist = Math.hypot(dx, dy);
      if (dist < 0.8) {
        n.x = tx; n.y = ty;
        n.sign = n.sign > 0 ? -1 : 1;
        n.wait = 0.6 + (r.speed % 9) * 0.08;
        n.sprite.anims.stop();
        n.sprite.setFrame(this.frameFor(false, n.dir));
        this.placeWalker(n);
        continue;
      }
      const step = Math.min(dist, r.speed * dt);
      const nx = n.x + (dx / dist) * step;
      const ny = n.y + (dy / dist) * step;
      if (!this.canStand(nx, ny, false) || this.personInWay(nx, ny, 6, n)) {
        n.sign = n.sign > 0 ? -1 : 1;
        n.wait = 0.5;
        n.sprite.anims.stop();
        n.sprite.setFrame(this.frameFor(false, n.dir));
        this.placeWalker(n);
        continue;
      }
      n.x = nx; n.y = ny;
      n.dir = Math.abs(dx) >= Math.abs(dy) ? (dx > 0 ? 'right' : 'left') : (dy > 0 ? 'down' : 'up');
      n.sprite.anims.play(`${r.look}-walk-${n.dir}`, true);
      n.sprite.anims.timeScale = r.speed / SPEED.walk;
      this.placeWalker(n);
    }
  }

  /** same screen-pixel snap as the player, so a walker does not shimmer against the ground */
  private placeWalker(n: Walker) {
    const z = this.zoom || 1;
    n.sprite.setPosition(Math.round(n.x * z) / z, Math.round(n.y * z) / z).setDepth(n.y);
  }

  private showBanner(text: string) {
    const el = document.getElementById('banner')!;
    el.textContent = text;
    el.classList.add('show');
    window.clearTimeout(this.bannerTimer);
    this.bannerTimer = window.setTimeout(() => el.classList.remove('show'), 2600);
  }
}
