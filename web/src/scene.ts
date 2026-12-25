import { Application, Container, FillGradient, Graphics, Text } from "pixi.js";
import { NO_JETS, attitudeJets, enginePower, type Cue, type Jets } from "./motion.ts";
import { anomalyTowards, orbitPoint, type Point } from "./orbits.ts";
import { SHIP_STATUS, type Body, type BodyKind, type Init, type Performative, type Ring, type Route } from "./protocol.ts";
import type { Soundscape } from "./soundscape.ts";
import { Gallery, type Look, type Picture } from "./sprites.ts";
import { World, type DrawnShip, type Frame, type Selection } from "./world.ts";

// Colours taken from the Orbit tokens.
const COLOR = {
  space: 0x060d1f, star: 0xe8f4ff, label: 0x9fb3cc, orbit: 0x22d3ee, brightCyan: 0x7ff6ff,
  sunCore: 0xfff4c2, sunMid: 0xffc23d, sunEdge: 0xff7a1a, corona: 0xffb347,
  hull: 0xf2f5f8, hullShade: 0x8a95a3, hullDeep: 0x323b48, yellow: 0xffd36b, lost: 0xff3b30, derelict: 0xff8a5c,
};
const ASTEROID_COLOR = { C: 0x5d6471, S: 0xb58a63, M: 0xa9b7c6 } as const;
/** Of the messages on the map: calls, offers, agreements, refusals; the others are news. */
const MESSAGE_COLOR: Partial<Record<Performative, number>> = {
  cfp: COLOR.yellow, request: COLOR.yellow, propose: COLOR.brightCyan, "accept-proposal": 0x7dffa8, agree: 0x7dffa8,
  refuse: COLOR.derelict, "reject-proposal": COLOR.derelict, failure: COLOR.lost, cancel: COLOR.lost,
};
const HULL_COLOR: Record<string, number> = { hauler: COLOR.hull, miner: COLOR.yellow };

// Everything is drawn to scale. When zoomed out, things too small to see keep a minimum
// size in pixels, chosen so that ships and stations still look smaller than planets.
const MIN_BODY_RADIUS_PX: Record<BodyKind, number> = { star: 8, planet: 4, moon: 2.2, asteroid: 1.2, station: 2.8, site: 5 };
const MIN_SHIP_LENGTH_PX = 6;
const SHIP_LENGTH = 1.22; // units, from the Orbit hauler
const STATION_REACH = [1, 1.25, 1.5]; // of the drawing of each level, in radii of the body
const DYSON_SEGMENT_LENGTH = 0.76; // of an open collector, along the ring
const SLOT_PITCH_PX = 10; // slots closer than this are drawn as one line
const DRAWING_RADIUS = 200; // bodies are drawn at this radius: PixiJS picks circle smoothness from it
const MAX_ZOOM = 220; // pixels per unit
const MESSAGE_MS = 1500; // how long a message stays on the map
const ENGINE_MS = 150; // how long the engines take to change
const JET_MS = 80; // the same for the attitude thrusters
const SPIN_MS = 350; // how long they work to start or stop a turn

// Below these sizes in pixels the Orbit drawings are a blur: a simple icon reads better.
const DETAIL_RADIUS_PX: Record<BodyKind, number> = { star: 0, planet: 5, moon: 5, asteroid: 14, station: 12, site: Infinity };
const DETAIL_SHIP_LENGTH_PX = 18;
const OPENING_LENGTH_PX = 5; // of a founder that becomes a station, which is much larger

/** Something on the map: an icon from afar, and while its drawing loads, then the drawing. */
interface Item { node: Container; icon: Container; picture: Picture | null }
/** `next` is the coming level of a station that is changing shape. */
interface BodyNode extends Item { label: Text | null; next: Picture | null }
/** `power` and `jets` are those of the engines, as shown. `spin` follows the one of the ship, a little later. */
interface ShipNode extends Item { flame: Graphics; power: number; jets: Jets; spin: number }

function item(icon: Container, picture: Picture | null): Item {
  const node = new Container();
  node.addChild(icon);
  if (picture) node.addChild(picture.node);
  return { node, icon, picture };
}

/** Choose between icon and drawing, and size the chosen one. */
function showItem({ icon, picture }: Item, detailed: boolean, look: Look): void {
  const drawn = detailed && !!picture?.update(look);
  icon.visible = !drawn;
  if (picture) picture.node.visible = drawn;
}

/** Deterministic generator: the shape of an asteroid depends only on its seed. */
function seededRandom(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 2 ** 32;
  };
}

/** Stops are [offset, colour, alpha]. */
const radialGradient = (stops: [number, number, number][]) => new FillGradient({
  type: "radial", center: { x: 0.5, y: 0.5 }, innerRadius: 0, outerCenter: { x: 0.5, y: 0.5 }, outerRadius: 0.5,
  textureSpace: "local",
  colorStops: stops.map(([offset, c, alpha]) => ({
    offset, color: `rgba(${c >> 16},${(c >> 8) & 255},${c & 255},${alpha})`,
  })),
});

/** Icon of a body, with radius DRAWING_RADIUS: the scene then scales it to pixels. */
function drawBody(b: Body): Container {
  const g = new Graphics();
  const circle = (x: number, y: number, r: number) => g.circle(x * DRAWING_RADIUS, y * DRAWING_RADIUS, r * DRAWING_RADIUS);
  const polygon = (points: number[]) => g.poly(points.map((v) => v * DRAWING_RADIUS));
  switch (b.kind) {
    case "star":
      circle(0, 0, 2.1).fill(radialGradient([[0, COLOR.corona, 0.75], [0.46, COLOR.corona, 0.5], [0.62, COLOR.corona, 0.16], [1, COLOR.corona, 0]]));
      circle(0, 0, 1).fill(radialGradient([[0, COLOR.sunCore, 1], [0.55, COLOR.sunMid, 1], [1, COLOR.sunEdge, 1]]));
      break;
    case "planet":
    case "moon":
      circle(0, 0, 1.18).fill({ color: COLOR.star, alpha: 0.12 });
      circle(0, 0, 1).fill(b.color ?? "#b3b0a6");
      circle(-0.28, -0.32, 0.55).fill({ color: 0xffffff, alpha: 0.14 });
      break;
    case "asteroid": {
      const random = seededRandom(b.shapeSeed ?? 0), points: number[] = [];
      const f1 = random() * 6.28, f2 = random() * 6.28, sides = 22;
      for (let k = 0; k < sides; k++) {
        const th = (k / sides) * 2 * Math.PI;
        const d = 0.88 + 0.1 * Math.sin(2 * th + f1) + 0.06 * Math.sin(3 * th + f2) + 0.07 * (random() - 0.5);
        points.push(d * Math.cos(th), d * Math.sin(th));
      }
      polygon(points).fill(ASTEROID_COLOR[b.spectralClass ?? "C"]);
      circle(-0.2, 0.15, 0.2).fill({ color: 0x000814, alpha: 0.3 });
      circle(0.3, -0.25, 0.13).fill({ color: 0x000814, alpha: 0.3 });
      break;
    }
    case "station": {
      const octagon = (r: number) => Array.from({ length: 8 }, (_, k) => {
        const th = Math.PI / 8 + (k * Math.PI) / 4;
        return [r * Math.cos(th), r * Math.sin(th)];
      }).flat();
      polygon([-0.95, -0.09, 0.95, -0.09, 0.95, 0.09, -0.95, 0.09]).fill(COLOR.hullShade);
      polygon([-0.09, -0.95, 0.09, -0.95, 0.09, 0.95, -0.09, 0.95]).fill(COLOR.hullShade);
      polygon(octagon(0.6)).fill(COLOR.hull);
      polygon(octagon(0.38)).fill(COLOR.hullDeep);
      circle(0, 0, 0.2).fill(COLOR.brightCyan);
      break;
    }
    case "site": // a dashed circle where the station will be
      for (let k = 0; k < 8; k++) {
        const from = (k * Math.PI) / 4;
        g.moveTo(DRAWING_RADIUS * Math.cos(from), DRAWING_RADIUS * Math.sin(from)).arc(0, 0, DRAWING_RADIUS, from, from + Math.PI / 7);
      }
      g.stroke({ color: COLOR.brightCyan, width: 0.12 * DRAWING_RADIUS, alpha: 0.8 });
      break;
  }
  return g;
}

/** Icon of a ship of length 1, nose to the right. */
function drawShip(hull: string): Container {
  const g = new Graphics();
  if (hull === "collector") { // panels across the nose
    g.rect(0.2, -0.5, 0.16, 1).fill(COLOR.brightCyan);
    g.rect(-0.3, -0.2, 0.5, 0.4).fill(COLOR.hull);
    return g;
  }
  if (hull === "founder") { // a station folded around its core
    g.rect(-0.5, -0.12, 0.3, 0.24).fill(COLOR.hullShade);
    g.poly([0.5, 0, 0.3, -0.26, -0.24, -0.26, -0.24, 0.26, 0.3, 0.26]).fill(COLOR.hull);
    g.circle(0.04, 0, 0.13).fill(COLOR.brightCyan);
    return g;
  }
  g.poly([0.5, 0, 0.12, -0.17, -0.42, -0.17, -0.5, -0.1, -0.5, 0.1, -0.42, 0.17, 0.12, 0.17]).fill(HULL_COLOR[hull] ?? COLOR.hull);
  g.rect(-0.36, -0.09, 0.4, 0.18).fill(COLOR.hullDeep);
  return g;
}

/** The flame of an icon at full power: a ship is 1 long. */
const drawFlame = () => new Graphics().poly([0, 0.15, -0.9, 0, 0, -0.15]).fill({ color: COLOR.brightCyan, alpha: 0.8 });

export class Scene {
  animated = true;
  selection: Selection = null;
  pinned: NonNullable<Selection>[] = []; // marked too, less than the selection
  following = false;
  world: World | null = null;
  private sound: Soundscape | null = null;
  private center: Point = { x: 0, y: 0 };
  private zoom = 1; // pixels per unit
  private readonly app: Application;
  private readonly onSelect: (s: Selection) => void;
  private readonly onFrame: (f: Frame) => void;
  private readonly background = new Graphics();
  private readonly lines = new Graphics();
  private readonly bodyLayer = new Container();
  private readonly shipLayer = new Container();
  private readonly marker = new Graphics();
  private readonly labelLayer = new Container();
  private bodyNodes: BodyNode[] = [];
  private shownBodies: readonly Body[] = [];
  private bodyName: (name: string) => string = (name) => name;
  private readonly shipNodes = new Map<number, ShipNode>();
  private readonly gallery = new Gallery();
  private lastFrame: Frame | null = null;
  private clock = 0; // of the animations, in ms: it stops with the simulation
  private readonly listeners = new AbortController();

  static async create(
    host: HTMLElement, onSelect: (s: Selection) => void, onFrame: (f: Frame) => void,
  ): Promise<Scene> {
    const app = new Application();
    await app.init({ resizeTo: host, background: COLOR.space, antialias: true, autoDensity: true, resolution: Math.min(devicePixelRatio, 2) });
    host.append(app.canvas);
    return new Scene(app, onSelect, onFrame);
  }

  private constructor(app: Application, onSelect: (s: Selection) => void, onFrame: (f: Frame) => void) {
    this.app = app;
    this.onSelect = onSelect;
    this.onFrame = onFrame;
    app.stage.addChild(this.background, this.lines, this.bodyLayer, this.shipLayer, this.marker, this.labelLayer);
    this.drawBackground();
    app.renderer.on("resize", () => this.drawBackground());
    this.listen(app.canvas);
    app.ticker.add(() => this.render());
  }

  destroy(): void {
    this.listeners.abort();
    this.app.destroy({ removeView: true }, { children: true });
    this.gallery.destroy();
  }

  load(world: World, sound: Soundscape): void {
    this.world = world;
    this.sound = sound;
    this.lastFrame = null;
    for (const layer of [this.bodyLayer, this.shipLayer, this.labelLayer]) {
      for (const child of layer.removeChildren()) child.destroy({ children: true });
    }
    this.shipNodes.clear();
    this.bodyNodes = [];
    this.shownBodies = [];
    this.showBodies(world.init.bodies);
    this.showAll();
  }

  /** Draw the bodies that are new, or that have changed since the last time. */
  private showBodies(bodies: readonly Body[]): void {
    bodies.forEach((b, i) => {
      if (b === this.shownBodies[i]) return;
      const old = this.bodyNodes[i];
      old?.node.destroy({ children: true });
      old?.label?.destroy();
      const drawn = item(drawBody(b), this.gallery.body(b));
      this.bodyLayer.addChild(drawn.node);
      const label = b.kind === "asteroid" || b.kind === "star" ? null : this.labelLayer.addChild(new Text({
        text: this.bodyName(b.name),
        style: { fill: COLOR.label, fontSize: 12, fontFamily: '"Space Grotesk", system-ui, sans-serif' },
      }));
      this.bodyNodes[i] = { ...drawn, label, next: null };
    });
    this.shownBodies = bodies;
    // star, planets and stations stay above the asteroids
    bodies.forEach((b, i) => { if (b.kind !== "asteroid") this.bodyLayer.addChild(this.bodyNodes[i]!.node); });
  }

  /** Labels are the only text in the scene: call it when the language changes. */
  setLabels(bodyName: (name: string) => string): void {
    this.bodyName = bodyName;
    this.world?.init.bodies.forEach((b, i) => {
      const label = this.bodyNodes[i]?.label;
      if (label) label.text = bodyName(b.name);
    });
  }

  /** Nothing is drawn, nor heard from nearby, while another view covers the map. */
  setRunning(running: boolean): void {
    if (running) this.app.ticker.start();
    else {
      this.app.ticker.stop();
      this.sound?.hide();
    }
  }

  /** The whole world on screen. */
  showAll(): void {
    this.following = false;
    this.center = { x: 0, y: 0 };
    this.zoom = this.minZoom() * 2;
  }

  /** When the view follows something, it goes on with the new selection. */
  select(s: Selection): void {
    this.selection = s;
    this.following &&= s !== null;
    if (this.following) this.zoom = Math.min(this.zoom, this.zoomFor(s!, 3)); // a planet after a ship must fit
  }

  zoomToSelection(): void {
    if (!this.world || !this.selection) return;
    this.zoom = this.zoomFor(this.selection, 8);
    this.following = true;
  }

  /** The zoom at which the screen is as wide as `radii` times the radius of something. */
  private zoomFor(s: NonNullable<Selection>, radii: number): number {
    const r = s.type === "body" ? this.world!.init.bodies[s.id]!.radius : SHIP_LENGTH;
    return Math.min(MAX_ZOOM, Math.min(this.app.screen.width, this.app.screen.height) / (r * radii));
  }

  private minZoom(): number {
    const { width, height } = this.app.screen;
    return (0.24 * Math.min(width, height)) / (this.world?.init.boundary ?? 1);
  }

  private toScreen(p: Point): Point {
    // world y points up, screen y points down
    return {
      x: (p.x - this.center.x) * this.zoom + this.app.screen.width / 2,
      y: (this.center.y - p.y) * this.zoom + this.app.screen.height / 2,
    };
  }

  private onScreen(p: Point, reach: number): boolean {
    const { width, height } = this.app.screen;
    return p.x > -reach && p.y > -reach && p.x < width + reach && p.y < height + reach;
  }

  private drawBackground(): void {
    const { width, height } = this.app.screen, random = seededRandom(7);
    this.background.clear();
    for (let k = 0; k < (width * height) / 5000; k++) {
      this.background.circle(random() * width, random() * height, 0.4 + random() * 0.5)
        .fill({ color: COLOR.star, alpha: 0.12 + random() * 0.35 });
    }
  }

  private position(s: Selection, f: Frame): Point | undefined {
    if (!s) return undefined;
    return s.type === "body" ? f.bodies[s.id] : f.ships.find((n) => n.id === s.id);
  }

  private bodyRadiusPx(b: Body): number {
    return Math.max(b.radius * this.zoom, MIN_BODY_RADIUS_PX[b.kind]);
  }

  /** How far its drawing goes: the name and the circle around it stay out of it. */
  private reachPx(b: Body): number {
    return this.bodyRadiusPx(b) * (STATION_REACH[(b.level ?? 1) - 1] ?? 1);
  }

  private shipLengthPx(id: number): number {
    const length = this.world?.init.ships[id]?.hull === "collector" ? DYSON_SEGMENT_LENGTH : SHIP_LENGTH;
    return Math.max(length * this.zoom, MIN_SHIP_LENGTH_PX);
  }

  /** From afar the collectors in their slots are part of the line of the ring. */
  private inRingLine(s: DrawnShip): boolean {
    const ring = this.world?.init.ring;
    return s.status === SHIP_STATUS.installed && !!ring && this.slotPitchPx(ring) < SLOT_PITCH_PX;
  }

  private slotPitchPx(ring: Ring): number {
    return (2 * Math.PI * ring.radius * this.zoom) / ring.slotCount;
  }

  private radiusPx(s: NonNullable<Selection>): number {
    const { bodies } = this.world!.init;
    if (s.type === "body") return this.reachPx(bodies[s.id]!);
    const ship = this.lastFrame?.ships.find((n) => n.id === s.id), site = bodies[ship?.parkedAt ?? -1];
    return ship?.state === "opening" && site ? this.bodyRadiusPx(site) : this.shipLengthPx(s.id) / 2; // as large as it becomes
  }

  private render(): void {
    const world = this.world, f = world?.frame(performance.now());
    if (!world || !f) return;
    this.lastFrame = f;
    if (world.init.bodies !== this.shownBodies) this.showBodies(world.init.bodies);
    const elapsed = this.app.ticker.deltaMS;
    if (!f.paused) this.clock += elapsed;
    const cue = (k: number, power = 0, jets = NO_JETS, digging = false): Cue | undefined =>
      this.animated ? { time: this.clock + 397 * k, power, jets, digging } : undefined;
    const part = (ms: number) => 1 - Math.exp(-elapsed / ms); // of the way to a new value
    const selected = this.position(this.selection, f);
    if (this.following && selected) this.center = { x: selected.x, y: selected.y };

    this.drawLines(world.init, f);
    const resolution = this.app.renderer.resolution;
    const star = this.toScreen(f.bodies[world.init.bodies.findIndex((b) => b.kind === "star")] ?? { x: 0, y: 0 });
    this.bodyNodes.forEach((drawn, k) => {
      const { node, icon, label } = drawn;
      const body = world.init.bodies[k]!, p = this.toScreen(f.bodies[k]!), r = this.bodyRadiusPx(body);
      node.position.set(p.x, p.y);
      icon.scale.set(r / DRAWING_RADIUS);
      // what is off screen needs no drawing, so its texture is not even loaded
      node.visible = this.onScreen(p, 3 * r);
      if (node.visible) {
        const lightAngle = Math.atan2(star.y - p.y, star.x - p.x);
        const detailed = r >= DETAIL_RADIUS_PX[body.kind], look: Look = { unit: r, resolution, lightAngle, cue: cue(k) };
        showItem(drawn, detailed, look);
        this.showRefit(drawn, body, f.stations.find((s) => s.body === k)?.refit ?? null, detailed, look);
      }
      if (label) {
        const parent = body.parent >= 0 ? this.toScreen(f.bodies[body.parent]!) : null;
        // moons and stations drawn against their planet have no room for a name
        label.visible = !parent || Math.hypot(p.x - parent.x, p.y - parent.y) > 34;
        label.position.set(Math.round(p.x + this.reachPx(body) * 1.18 + 6), Math.round(p.y - 8));
      }
    });
    for (const s of f.ships) {
      const hull = world.init.ships[s.id]?.hull ?? "hauler";
      let drawn = this.shipNodes.get(s.id);
      if (!drawn) {
        const icon = drawShip(hull), flame = drawFlame();
        flame.x = -0.45;
        icon.addChild(flame);
        drawn = { ...item(icon, this.gallery.ship(hull)), flame, power: 0, jets: NO_JETS, spin: s.spin };
        // a hauler that stops on top of a miner is drawn above it
        this.shipLayer.addChildAt(drawn.node, hull === "miner" ? 0 : this.shipLayer.children.length);
        this.shipNodes.set(s.id, drawn);
      }
      const { node, icon } = drawn, p = this.toScreen(s);
      const opens = s.state === "opening", length = opens ? SHIP_LENGTH * this.zoom : this.shipLengthPx(s.id);
      const power = enginePower(s, world.init) * (1 - drawn.jets.back); // the jets that brake work alone
      drawn.power += (power - drawn.power) * part(ENGINE_MS);
      if (!f.paused) {
        const { side, turn, back } = drawn.jets, wanted = attitudeJets(s, drawn.spin, world.init), k = part(JET_MS);
        drawn.jets = { side: side + (wanted.side - side) * k, turn: turn + (wanted.turn - turn) * k, back: back + (wanted.back - back) * k };
        drawn.spin += (s.spin - drawn.spin) * part(SPIN_MS);
      }
      node.visible = !this.inRingLine(s) && this.onScreen(p, (opens ? 8 : 2) * length); // a founder grows as large as a station
      if (!node.visible) continue;
      node.position.set(p.x, p.y);
      icon.scale.set(Math.max(length, MIN_SHIP_LENGTH_PX));
      drawn.flame.visible = this.animated && drawn.power > 0.02;
      drawn.flame.scale.set(drawn.power, 0.5 + 0.5 * drawn.power);
      showItem(drawn, length >= (opens ? OPENING_LENGTH_PX : DETAIL_SHIP_LENGTH_PX), {
        unit: length, resolution, deployed: s.opening, load: s.load,
        cue: cue(s.id, drawn.power, drawn.jets, s.state === "digging" && s.opening === 1),
      });
      node.rotation = -s.heading;
      node.tint = s.status === SHIP_STATUS.lost ? COLOR.lost : s.status === SHIP_STATUS.derelict ? COLOR.derelict : 0xffffff;
    }
    if (this.shipNodes.size > f.ships.length) this.dropShips(new Set(f.ships.map((s) => s.id)));
    this.marker.clear();
    for (const s of f.ships) { // derelicts stand out even from afar
      if (s.status !== SHIP_STATUS.derelict) continue;
      const p = this.toScreen(s);
      this.marker.circle(p.x, p.y, this.shipLengthPx(s.id) / 2 + 3).stroke({ color: COLOR.derelict, width: 1.25, alpha: 0.9 });
    }
    for (const s of this.pinned) {
      const at = this.position(s, f);
      if (!at) continue;
      const p = this.toScreen(at);
      this.marker.circle(p.x, p.y, this.radiusPx(s) + 7).stroke({ color: COLOR.star, width: 1.25, alpha: 0.8 });
    }
    if (selected) {
      const p = this.toScreen(selected);
      this.marker.circle(p.x, p.y, this.radiusPx(this.selection!) + 7).stroke({ color: COLOR.brightCyan, width: 1.5 });
    }
    this.sound?.frame(f, { center: this.center, zoom: this.zoom, width: this.app.screen.width, height: this.app.screen.height }, this.shipNodes, performance.now());
    this.onFrame(f);
  }

  /** The next level of a station appears over the one that is there, while it changes shape. */
  private showRefit(drawn: BodyNode, body: Body, done: number | null, detailed: boolean, look: Look): void {
    if (done !== null && !drawn.next && this.animated) {
      drawn.next = this.gallery.body({ ...body, level: (body.level ?? 1) + 1 });
      if (drawn.next) drawn.node.addChild(drawn.next.node);
    }
    if (!drawn.next) return;
    drawn.next.node.visible = done !== null && this.animated && detailed && drawn.next.update(look);
    drawn.next.node.alpha = done ?? 0;
  }

  /** Founders that have become a station are no longer among the ships. */
  private dropShips(present: ReadonlySet<number>): void {
    for (const [id, { node }] of this.shipNodes) {
      if (present.has(id)) continue;
      node.destroy({ children: true });
      this.shipNodes.delete(id);
    }
  }

  private drawLines(init: Init, f: Frame): void {
    const g = this.lines.clear();
    const o = this.toScreen({ x: 0, y: 0 });
    g.circle(o.x, o.y, init.boundary * this.zoom).stroke({ color: COLOR.label, width: 1, alpha: 0.25 });
    init.bodies.forEach((b, k) => {
      const isSelected = this.selection?.type === "body" && this.selection.id === k;
      if (!b.orbit || (b.kind === "asteroid" && !isSelected)) return;
      const center = f.bodies[b.parent]!, steps = 360;
      // vertices are denser near the centre of the view, so the line stays smooth at any zoom
      const here = anomalyTowards(b.orbit, { x: this.center.x - center.x, y: this.center.y - center.y });
      const points: number[] = [];
      for (let j = 0; j < steps; j++) {
        const u = (2 * j) / steps - 1;
        const q = orbitPoint(b.orbit, here + Math.PI * u ** 3);
        const p = this.toScreen({ x: center.x + q.x, y: center.y + q.y });
        points.push(p.x, p.y);
      }
      g.poly(points, true).stroke({ color: COLOR.orbit, width: 1, alpha: isSelected ? 0.7 : 0.22 });
    });
    this.drawRing(g, init, f);
    for (const s of f.ships) if (s.route) this.drawRoute(g, s, s.route, f.tick);
    this.drawMessages(g, init, f);
  }

  /** A line from who speaks to each of those who listen, that fades away. */
  private drawMessages(g: Graphics, init: Init, f: Frame): void {
    const now = performance.now(), ships = new Map(f.ships.map((s) => [s.id, s]));
    const place = (agent: string): Point | undefined => {
      const who = World.whoIs(agent, init);
      return who?.type === "body" ? f.bodies[who.id] : who ? ships.get(who.id) : undefined;
    };
    const messages = this.world!.messages;
    for (let k = messages.length - 1; k >= 0; k--) {
      const { at, message } = messages[k]!, age = (now - at) / MESSAGE_MS;
      if (age >= 1) break;
      const from = place(message.sender);
      if (!from) continue;
      const a = this.toScreen(from);
      for (const name of message.receiver) {
        const to = place(name);
        if (!to) continue;
        const b = this.toScreen(to);
        g.moveTo(a.x, a.y).lineTo(b.x, b.y);
      }
      g.stroke({ color: MESSAGE_COLOR[message.performative] ?? COLOR.label, width: 1.25, alpha: 0.8 * (1 - age) });
    }
  }

  /** What is left of a planned trip, up to the point where ship and target will meet. */
  private drawRoute(g: Graphics, s: DrawnShip, route: Route, tick: number): void {
    const isSelected = this.selection?.type === "ship" && this.selection.id === s.id;
    const start = this.toScreen(s);
    g.moveTo(start.x, start.y);
    let end = start;
    for (const [t, x, y] of route.points) {
      if (t <= tick) continue;
      end = this.toScreen({ x, y });
      g.lineTo(end.x, end.y);
    }
    g.stroke({ color: COLOR.yellow, width: isSelected ? 1.75 : 1, alpha: isSelected ? 0.95 : 0.28 });
    if (isSelected) g.circle(end.x, end.y, 4).stroke({ color: COLOR.yellow, width: 1.5 });
  }

  /** The Dyson ring. From afar a line, bright where the collectors are; from nearby a mark for
   * each slot, under the collectors. */
  private drawRing(g: Graphics, init: Init, f: Frame): void {
    if (!init.ring) return;
    const { parent, radius, slotCount, n } = init.ring;
    const c = this.toScreen(f.bodies[parent]!), r = radius * this.zoom, pitch = (2 * Math.PI) / slotCount;
    g.circle(c.x, c.y, r).stroke({ color: COLOR.orbit, width: 1, alpha: 0.3 });
    if (this.slotPitchPx(init.ring) < SLOT_PITCH_PX) {
      for (const s of f.ships) {
        if (s.status !== SHIP_STATUS.installed) continue;
        const p = this.toScreen(s), a = Math.atan2(p.y - c.y, p.x - c.x);
        g.moveTo(c.x + r * Math.cos(a - pitch / 2), c.y + r * Math.sin(a - pitch / 2));
        g.lineTo(c.x + r * Math.cos(a + pitch / 2), c.y + r * Math.sin(a + pitch / 2));
      }
      g.stroke({ color: COLOR.brightCyan, width: 3, alpha: 0.95 });
      return;
    }
    const half = Math.max(DYSON_SEGMENT_LENGTH / radius, 3 / r) / 2; // half the angle a segment covers
    for (let k = 0; k < slotCount; k++) {
      const a = -(n * f.tick + (k + 0.5) * pitch);
      g.moveTo(c.x + r * Math.cos(a - half), c.y + r * Math.sin(a - half));
      g.lineTo(c.x + r * Math.cos(a + half), c.y + r * Math.sin(a + half));
    }
    g.stroke({ color: COLOR.orbit, width: 1.5, alpha: 0.45 });
  }

  private listen(canvas: HTMLCanvasElement): void {
    const options = { signal: this.listeners.signal };
    let grab: { x: number; y: number; moved: number } | null = null;
    canvas.style.touchAction = "none";
    canvas.addEventListener("pointerdown", (e) => {
      grab = { x: e.clientX, y: e.clientY, moved: 0 };
      canvas.setPointerCapture(e.pointerId);
    }, options);
    canvas.addEventListener("pointermove", (e) => {
      if (!grab) return;
      const dx = e.clientX - grab.x, dy = e.clientY - grab.y;
      grab = { x: e.clientX, y: e.clientY, moved: grab.moved + Math.hypot(dx, dy) };
      if (grab.moved < 4) return;
      this.following = false;
      this.center = { x: this.center.x - dx / this.zoom, y: this.center.y + dy / this.zoom };
    }, options);
    canvas.addEventListener("pointerup", (e) => {
      if (grab && grab.moved < 4) this.pick(e.offsetX, e.offsetY);
      grab = null;
    }, options);
    canvas.addEventListener("pointercancel", () => { grab = null; }, options);
    canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      const lines = e.deltaMode === WheelEvent.DOM_DELTA_LINE ? 16 : 1;
      const next = Math.min(MAX_ZOOM, Math.max(this.minZoom(), this.zoom * Math.exp(-e.deltaY * lines * 0.0015)));
      if (!this.following) { // the point under the cursor stays put
        const dx = e.offsetX - this.app.screen.width / 2, dy = e.offsetY - this.app.screen.height / 2;
        const k = 1 / this.zoom - 1 / next;
        this.center = { x: this.center.x + dx * k, y: this.center.y - dy * k };
      }
      this.zoom = next;
    }, { ...options, passive: false });
  }

  private pick(x: number, y: number): void {
    const f = this.lastFrame;
    if (!f || !this.world) return;
    // from afar the ships around a station cover it: its name selects it too
    const named = this.bodyNodes.findIndex(({ label: l }) =>
      l?.visible && x >= l.x && x <= l.x + l.width && y >= l.y && y <= l.y + l.height);
    if (named >= 0) return this.onSelect({ type: "body", id: named });
    let best: Selection = null, lowest = Infinity;
    const consider = (s: NonNullable<Selection>, p: Point) => {
      const q = this.toScreen(p), d = Math.hypot(q.x - x, q.y - y), r = this.radiusPx(s);
      // among overlapping things the smallest wins: a ship over its planet stays selectable
      // from afar ships are drawn larger than they are: they count as small anyway
      const rank = Math.max(d, s.type === "ship" ? Math.min(r, 2) : r);
      if (d <= r + 8 && rank < lowest) { lowest = rank; best = s; }
    };
    f.ships.forEach((s) => { if (!this.inRingLine(s)) consider({ type: "ship", id: s.id }, s); });
    f.bodies.forEach((p, id) => consider({ type: "body", id }, p));
    this.onSelect(best);
  }
}
