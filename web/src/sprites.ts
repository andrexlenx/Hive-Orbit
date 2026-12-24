// The Orbit drawings, turned into textures for the map.
// PixiJS needs pixels: each drawing starts small and is redrawn sharper when it grows on screen.

import { Container, Graphics, ImageSource, Sprite, Texture } from "pixi.js";
import { MOTIONS, type Cue, type Moving } from "./motion.ts";
import { OPENING, along, type Stretch } from "./opening.ts";
import type { Body } from "./protocol.ts";

const FILES = import.meta.glob<string>("./art/*.svg", { query: "?url", import: "default", eager: true });
const SIZES = [64, 128, 256, 512, 1024, 2048]; // widths in pixels
const FIRST_SIZE = 3; // of a whole drawing: only parts can be smaller
/** Where the light comes from in the drawings, as an angle on screen: the upper left. */
const DRAWN_LIGHT = Math.atan2(-200, -180);

interface Drawing {
  file: string;
  size: number; // canvas units that match one unit of the node: a body radius or a ship length
  remove?: string[]; // parts that belong to the scene around the subject
  folding?: Folding[]; // parts that come out from under the subject
  cargo?: Part[]; // containers, in the order in which they fill the hold
  backwards?: boolean; // drawn with its nose to the left
  becomes?: Drawing; // the station that grows around it
}

/** A part with a texture of its own. */
interface Part { part: string }

/** A part that moves between the place it is drawn at and the one in its `data-stowed`. */
interface Folding extends Part {
  inside?: string; // the folding part that carries it
  above?: boolean; // on top of the subject, not under it
  out?: Stretch; // of the deployment, in which it comes out: without it, it is always out
  back?: Stretch; // in which it folds again
}

// the legs reach the rock first, then the drill comes out; the other way round to leave
const LEGS = { out: [0, 0.5] as Stretch }, DRILL = { out: [0.5, 1] as Stretch }; // LEGS_OUT in hive_orbit/physics/flight/motion.py

/** By level. They have the same scale, so the higher ones reach further than the radius of the body. */
const STATIONS: Drawing[] = ["MegaStation", "MegaStation2", "MegaStation3"].map((file) => ({ file, size: 1140 }));
/** Canvas units in one unit of the world. */
const SHIP_SCALE = 1000, STATION_SCALE = 380;
/** Half the width of the core, in canvas units: the one of a founder grows into the one of the station. */
const FOUNDER_CORE = 212, STATION_CORE = 140;

const SHIPS: Record<string, Drawing> = {
  // ten containers of 0.4 units each. The two rows fill together, from the engines to the nose
  hauler: { file: "Hauler", size: 1220, remove: ["exhaust", "jets"],
    cargo: [1, 6, 2, 7, 3, 8, 4, 9, 5, 10].map((n) => ({ part: `cargo-${n}` })) },
  miner: { file: "Miner", size: 1220, remove: ["exhaust", "jets", "asteroid", "effects"], folding: [
    { part: "drill", ...DRILL },
    { part: "leg-port", ...LEGS }, { part: "leg-port-shin", inside: "leg-port", ...LEGS },
    { part: "leg-starboard", ...LEGS }, { part: "leg-starboard-shin", inside: "leg-starboard", ...LEGS },
  ] },
  // its nose is the side of the panels, sized by its length along the ring
  collector: { file: "DysonSegment", size: 760, remove: ["exhaust", "jets", "sun"], backwards: true, folding: [
    { part: "wing-up", out: [0, 1] }, { part: "wing-down", out: [0, 1] },
    // these do not move: they are here to stay under the wings
    { part: "thruster-bow-port" }, { part: "thruster-bow-starboard" },
  ] },
  founder: { file: "Founder", size: 1220, remove: ["exhaust", "jets"], becomes: STATIONS[0]!, folding: [
    ...["fore-port", "aft-port", "fore-starboard", "aft-starboard"].map((side) => ({ part: `arm-${side}`, above: true, out: OPENING.arms })),
    // from the nearest to the core, which covers the others
    ...[1, 2, 3].flatMap((n) => ["fore-port", "aft-port", "fore-starboard", "aft-starboard"]
      .map((side) => ({ part: `solar-${side}-${n}`, out: OPENING.panels, back: OPENING.stow }))),
    { part: "bow", back: OPENING.strip }, { part: "engines", back: OPENING.strip },
  ] },
};
// long asteroids reach the edge of their contact circle only with the tips
// the engine knows these outlines too: art/make_outlines.py measures them, with the same sizes
const ASTEROIDS: Record<string, Drawing> = {
  C: { file: "AsteroidCarbon", size: 400 },
  S: { file: "AsteroidStony", size: 680 },
  M: { file: "AsteroidMetallic", size: 655 },
};
const PLANETS = new Set(["Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune"]);

function drawingOf(b: Body): Drawing | null {
  switch (b.kind) {
    case "star": return { file: "Sun", size: 400 };
    case "moon": return { file: "Moon", size: 400 };
    case "planet": return PLANETS.has(b.name) ? { file: b.name, size: b.name === "Saturn" ? 250 : 400 } : null;
    case "station": return STATIONS[(b.level ?? 1) - 1] ?? null;
    case "asteroid": return ASTEROIDS[b.spectralClass ?? "C"]!;
    case "site": return null;
  }
}

/** What a texture shows. `whole` is the drawing without its folding parts and its cargo, `unlit` a
 * planet without its lighting, `lighting` the lighting alone. The others are parts on their own. */
interface Portion {
  of: "whole" | "unlit" | "lighting" | Part | Moving;
  bare?: boolean; // without the parts that move: they have textures of their own
  stage?: number; // of a station that is not finished: only what has been built so far
}

const pixels = (text = "") => text.split(" ").map(parseFloat);

/** Reads each file once. */
class Files {
  private readonly read = new Map<string, Promise<SVGSVGElement>>();

  /** A copy, that can be changed. */
  async open(file: string): Promise<SVGSVGElement> {
    let svg = this.read.get(file);
    if (!svg) this.read.set(file, svg = this.load(file));
    return (await svg).cloneNode(true) as SVGSVGElement;
  }

  private async load(file: string): Promise<SVGSVGElement> {
    const response = await fetch(FILES[`./art/${file}.svg`]!);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return new DOMParser().parseFromString(await response.text(), "image/svg+xml").documentElement as unknown as SVGSVGElement;
  }
}

/** The elements that move as one. */
function find(svg: SVGSVGElement, { parts, lamps, every: [first, step] = [0, 1] }: Moving): SVGElement[] {
  const wanted = parts.map((name) => new RegExp(`^${name.replace("*", ".+")}$`));
  const named = [...svg.querySelectorAll<SVGElement>("[data-part]")].filter((e) => wanted.some((w) => w.test(e.dataset.part!)));
  const all = lamps ? named.flatMap((e) => [...e.children] as SVGElement[]) : named;
  return all.filter((_, k) => k % step === first);
}

/** One portion of a drawing, at the sharpest size asked so far. */
class Art {
  texture: Texture | null = null;
  width = 1; // of the canvas of the drawing, or of the part alone
  anchor = { x: 0.5, y: 0.5 }; // the centre of the subject, or the pivot of the part
  pivot = { x: 0, y: 0 }; // the same point, in canvas units
  stowed = { x: 0, y: 0, angle: 0 }; // how a folding part moves to go under the subject
  axis = 0; // angle of the horizontal axis of a part: some planets are drawn tilted
  flattening = 1; // height over width of a planet squashed by its spin
  private svg: SVGSVGElement | null = null;
  private level = -1;
  private busy = false;
  private closed = false;
  private readonly textures: Texture[] = [];
  private readonly files: Files;
  private readonly drawing: Drawing;
  private readonly portion: Portion;

  constructor(files: Files, drawing: Drawing, portion: Portion) {
    this.files = files;
    this.drawing = drawing;
    this.portion = portion;
  }

  /** Ask for a texture at least `pixels` wide. The one at hand stays in use until it is ready. */
  want(pixels: number): void {
    const found = SIZES.findIndex((s) => s >= pixels), least = typeof this.portion.of === "string" ? FIRST_SIZE : 0;
    const level = Math.max(found < 0 ? SIZES.length - 1 : found, least);
    if (this.busy || this.closed || level <= this.level) return;
    this.busy = true;
    this.draw(SIZES[level]!).then((texture) => {
      if (this.closed) { texture.destroy(true); return; }
      this.textures.push(texture);
      this.texture = texture;
      this.level = level;
      this.busy = false;
    }).catch((error: unknown) => console.error(`Drawing ${this.drawing.file} not available`, error)); // stays busy: no retry at every frame
  }

  destroy(): void {
    this.closed = true;
    for (const t of this.textures) t.destroy(true);
  }

  private async draw(width: number): Promise<Texture> {
    const svg = this.svg ??= this.cut(await this.files.open(this.drawing.file));
    const height = Math.max(Math.round(width * svg.viewBox.baseVal.height / svg.viewBox.baseVal.width), 1);
    svg.setAttribute("width", String(width));
    svg.setAttribute("height", String(height));
    const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(svg)], { type: "image/svg+xml" }));
    try {
      const image = new Image();
      image.src = url;
      await image.decode();
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      canvas.getContext("2d")!.drawImage(image, 0, 0, width, height);
      return new Texture({ source: new ImageSource({ resource: canvas, autoGenerateMipmaps: true }) });
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  /** Leave only this portion of the drawing. */
  private cut(svg: SVGSVGElement): SVGSVGElement {
    const { of, bare, stage } = this.portion, { folding = [], cargo = [], remove = [], file } = this.drawing;
    const part = (name: string) => svg.querySelector<SVGElement>(`[data-part="${name}"]`);
    const { width, height } = svg.viewBox.baseVal;
    const main = part("ship") ?? part("station") ?? part("globe") ?? part("asteroid");
    const [x = width / 2, y = height / 2] = pixels(main?.style.transformOrigin).filter(Number.isFinite);
    this.width = width;
    this.pivot = { x, y };
    this.anchor = { x: x / width, y: y / height };
    const alone = typeof of === "string" ? [] : "parts" in of ? find(svg, of) : [part(of.part)!];
    const spare = ["background", ...remove, ...[...folding, ...cargo].map((p) => p.part)].map(part);
    if (stage) spare.push(...[...svg.querySelectorAll<SVGElement>("[data-stage]")].filter((e) => Number(e.dataset.stage) > stage));
    if (bare) spare.push(...(MOTIONS[file] ?? []).flatMap((m) => find(svg, m)));
    for (const e of spare) if (e && !alone.some((a) => e.contains(a))) e.remove();
    if (typeof of !== "string") this.isolate(svg, alone, of);
    if (of === "unlit") part("lighting")?.remove();
    if (of === "lighting") {
      // the light is drawn on a round planet, turned, and only then squashed with it
      const squashed = main?.querySelector<SVGElement>(':scope > g[transform*="scale"]');
      const ratio = /scale\(1,\s*([\d.]+)\)/.exec(squashed?.getAttribute("transform") ?? "")?.[1];
      if (squashed && ratio) {
        this.flattening = Number(ratio);
        squashed.removeAttribute("transform");
      }
      const lighting = part("lighting");
      for (const child of [...svg.children]) if (!child.contains(lighting) && child.tagName !== "defs") child.remove();
      for (const p of svg.querySelectorAll("[data-part]")) if (!p.contains(lighting) && !lighting?.contains(p)) p.remove();
    }
    return svg;
  }

  /** Leave only some parts, on a canvas as large as they are. */
  private isolate(svg: SVGSVGElement, alone: SVGElement[], of: Part | Moving): void {
    const prune = (e: Element) => {
      for (const child of [...e.children]) {
        if (child.tagName === "defs" || alone.includes(child as SVGElement)) continue;
        if (!alone.some((a) => child.contains(a))) { child.remove(); continue; }
        if ("masked" in of) child.removeAttribute("clip-path"); // the map does it, after moving the part
        child.removeAttribute("display"); // the jets of a ship at rest are hidden
        prune(child);
      }
    };
    prune(svg);
    const first = alone[0]!, [x, y] = pixels(first.style.transformOrigin), move = first.dataset.stowed ?? "";
    if (alone.length === 1 && x && y) this.pivot = { x, y };
    this.stowed = {
      x: Number(/translateX\((.+)px\)/.exec(move)?.[1] ?? 0),
      y: Number(/translateY\((.+)px\)/.exec(move)?.[1] ?? 0),
      angle: Number(/rotate\((.+)deg\)/.exec(move)?.[1] ?? 0) * Math.PI / 180,
    };
    if ("shifted" in of && of.shifted) {
      svg.querySelector(`[data-part="${of.shifted.part}"]`)!.setAttribute("transform", `translate(${of.shifted.x})`);
    }
    document.body.append(svg); // the browser measures only what is in the page
    const canvas = svg.getScreenCTM()!.inverse();
    let left = Infinity, top = Infinity, right = -Infinity, bottom = -Infinity;
    for (const e of alone) {
      const box = (e as SVGGElement).getBBox(), m = canvas.multiply((e as SVGGElement).getScreenCTM()!), margin = reach(svg, e);
      this.axis = Math.atan2(m.b, m.a);
      for (const [u, v] of [[0, 0], [1, 0], [0, 1], [1, 1]] as const) {
        const p = new DOMPoint(box.x + u * box.width, box.y + v * box.height).matrixTransform(m);
        left = Math.min(left, p.x - margin); right = Math.max(right, p.x + margin);
        top = Math.min(top, p.y - margin); bottom = Math.max(bottom, p.y + margin);
      }
    }
    svg.remove();
    svg.setAttribute("viewBox", `${left} ${top} ${right - left} ${bottom - top}`);
    this.width = right - left;
    this.anchor = { x: (this.pivot.x - left) / (right - left), y: (this.pivot.y - top) / (bottom - top) };
  }
}

/** How far strokes and blurs go out of the box that the browser measures. */
function reach(svg: SVGSVGElement, e: SVGElement): number {
  const blurs = [e, ...e.querySelectorAll("[filter]")].map((f) => {
    const id = /#([^)"]+)/.exec(f.getAttribute("filter") ?? "")?.[1];
    return Number(id && svg.querySelector(`[id="${id}"] feGaussianBlur`)?.getAttribute("stdDeviation")) || 0;
  });
  return 4 + 3 * Math.max(...blurs);
}

/** Owns the textures: every body or ship with the same drawing shares them. */
export class Gallery {
  private readonly arts = new Map<string, Art>();
  private readonly files = new Files();

  body(b: Body): Picture | null {
    const drawing = drawingOf(b);
    if (!drawing) return null;
    if (b.kind === "asteroid") return new Picture(drawing.size, null, this.art(drawing, "whole"), b.tilt, b.mirror);
    if (b.kind === "planet" || b.kind === "moon") {
      return this.alive(drawing, new Picture(drawing.size, this.both(drawing, "unlit"), this.art(drawing, "lighting")));
    }
    return this.alive(drawing, new Picture(drawing.size, this.both(drawing, "whole")));
  }

  ship(hull: string): Picture | null {
    const drawing = SHIPS[hull];
    if (!drawing) return null;
    const picture = new Picture(drawing.size, this.both(drawing, "whole"));
    for (const f of drawing.folding ?? []) picture.addFolding(f, this.both(drawing, f));
    for (const c of drawing.cargo ?? []) picture.addContainer(this.art(drawing, c));
    if (drawing.backwards) picture.node.rotation = Math.PI;
    const { becomes } = drawing;
    if (becomes) picture.addGrowth(new Growth(OPENING.stages.map((_, k) => this.stage(becomes, k + 1))));
    return this.alive(drawing, picture);
  }

  destroy(): void {
    for (const a of this.arts.values()) a.destroy();
  }

  private alive(d: Drawing, picture: Picture): Picture {
    (MOTIONS[d.file] ?? []).forEach((m, k) => picture.addMoving(m, this.art(d, m, true, `moving ${k}`)));
    return picture;
  }

  /** A station with what has been built up to a stage. The last one is the whole station. */
  private stage(d: Drawing, n: number): Art {
    return n < OPENING.stages.length ? this.art(d, "whole", false, `stage ${n}`, n) : this.art(d, "whole");
  }

  private both(d: Drawing, of: Portion["of"]): Pair {
    return { still: this.art(d, of), bare: this.art(d, of, true) };
  }

  private art(d: Drawing, of: Portion["of"], bare = false, name = typeof of === "string" ? of : "part" in of ? of.part : "", stage?: number): Art {
    const key = `${d.file}:${name}:${bare}`;
    let art = this.arts.get(key);
    if (!art) this.arts.set(key, art = new Art(this.files, d, { of, bare, stage }));
    return art;
  }
}

/** The same portion with what moves, for when it is still, and without. */
interface Pair { still: Art; bare: Art }
/** Something shown with one texture. `pivot` is the point of the canvas that it turns around. */
interface Layer { node: Container; sprite: Sprite; pair: Pair; carrier: Layer | null; pivot: { x: number; y: number } }

/** How to show a picture. */
export interface Look {
  unit: number; // length in pixels of a body radius or of a ship
  resolution: number;
  lightAngle?: number;
  deployed?: number; // how far out the folding parts are, from 0 to 1
  load?: number; // how full the hold is, from 0 to 1
  cue?: Cue; // without it, nothing moves
}

/** A station that grows around the core of a founder. The core comes first, as large as the one of the
 * ship; then each stage shows more of the station, from the core outwards. */
class Growth {
  readonly node = new Container({ scale: SHIP_SCALE / STATION_SCALE });
  private readonly stages: { art: Art; sprite: Sprite; mask: Graphics }[];

  constructor(arts: Art[]) {
    this.stages = arts.map((art) => ({
      art, sprite: this.node.addChild(new Sprite()), mask: this.node.addChild(new Graphics().rect(0, 0, 1, 1).fill(0xffffff)),
    }));
  }

  /** `scale` is in pixels per canvas unit of the ship. True once the station covers all of the ship. */
  update(opening: number, scale: number, ask: (art: Art, scale: number) => boolean): boolean {
    let done = 0; // stages that are complete
    this.stages.forEach(({ art, sprite, mask }, k) => {
      const grown = along(OPENING.stages[k]!, opening), ready = opening > 0 && ask(art, (scale * SHIP_SCALE) / STATION_SCALE);
      const partial = k > 0 && grown < 1;
      sprite.visible = ready && grown > 0;
      mask.visible = sprite.visible && partial;
      if (!sprite.visible) return;
      dress(sprite, art);
      if (grown === 1) done = k + 1;
      sprite.mask = partial ? mask : null;
      if (k === 0) {
        const small = (FOUNDER_CORE / SHIP_SCALE) / (STATION_CORE / STATION_SCALE);
        sprite.scale.set((art.width / art.texture!.width) * (small + (1 - small) * grown));
      }
      const { x, y } = art.pivot, height = (art.width * art.texture!.height) / art.texture!.width;
      const edge = (far: number) => STATION_CORE + (far - STATION_CORE) * grown;
      mask.position.set(-edge(x), -edge(y));
      mask.scale.set(edge(x) + edge(art.width - x), edge(y) + edge(height - y));
    });
    this.stages.forEach(({ sprite }, k) => { if (k + 1 < done) sprite.visible = false; });
    return done > 1; // the docks are longer than the arms of the ship
  }
}

/** Smaller than this, in canvas pixels, only the engines are worth moving. */
const LIVELY_WIDTH = 140;

/** A drawing in the scene. What is `lit` turns to face the star, the rest does not. */
export class Picture {
  readonly node = new Container();
  private readonly size: number;
  private readonly base: Layer | null = null;
  private readonly subject = this.node.addChild(new Container());
  private readonly lowest = this.subject.addChild(new Container()); // flames and glows
  private readonly under = this.subject.addChild(new Container());
  private readonly middle = this.subject.addChild(new Container());
  private readonly over = this.subject.addChild(new Container());
  private growth: Growth | null = null;
  private readonly turning: Container | null = null;
  private readonly squashed = new Container();
  private readonly lit: { art: Art; sprite: Sprite } | null = null;
  private readonly folding: (Layer & { spec: Folding })[] = [];
  private readonly containers: Layer[] = [];
  private readonly moving: (Layer & { spec: Moving })[] = [];
  private mask: Graphics | null = null; // the face of a planet
  private readonly tilt: number;

  constructor(size: number, base: Pair | null, lit: Art | null = null, tilt = 0, mirror = 1) {
    this.size = size;
    this.tilt = tilt;
    if (base) {
      this.base = layer(base);
      this.middle.addChild(this.base.node);
    }
    if (lit) {
      const sprite = new Sprite();
      sprite.rotation = -DRAWN_LIGHT; // the light now comes from the right
      const mirrored = new Container({ scale: { x: 1, y: mirror } });
      mirrored.addChild(sprite);
      this.turning = this.squashed.addChild(new Container());
      this.turning.addChild(mirrored);
      this.over.addChild(this.squashed);
      this.lit = { art: lit, sprite };
    }
  }

  /** Add a part that folds, below what is already there or above it. What carries it must come first. */
  addFolding(spec: Folding, pair: Pair): void {
    const carrier = this.folding.find((f) => f.spec.part === spec.inside);
    const added = { ...layer(pair, carrier), spec };
    if (carrier) carrier.node.addChild(added.node);
    else if (spec.above) this.over.addChild(added.node);
    else this.under.addChildAt(added.node, 0);
    this.folding.push(added);
  }

  /** Add a container, above the rest. */
  addContainer(art: Art): void {
    const added = layer({ still: art, bare: art });
    this.over.addChild(added.node);
    this.containers.push(added);
  }

  /** Add the station that this ship will become. */
  addGrowth(growth: Growth): void {
    this.growth = growth;
    this.node.addChild(growth.node);
  }

  /** Add some parts that move by themselves. What carries them must come first. */
  addMoving(spec: Moving, art: Art): void {
    const carrier = this.folding.find((f) => f.spec.part === spec.inside) ?? this.moving.find((m) => m.spec.parts[0] === spec.inside);
    const added = { ...layer({ still: art, bare: art }, carrier), spec };
    (carrier?.node ?? (spec.below ? this.lowest : spec.masked ? this.middle : this.over)).addChild(added.node);
    this.moving.push(added);
  }

  /** Returns false while the drawing is not ready. */
  update({ unit, resolution, lightAngle = 0, deployed = 0, load = 0, cue }: Look): boolean {
    const scale = unit / this.size;
    this.node.scale.set(scale);
    // the width of the canvas is known only after the first texture: until then any size does
    const ask = (art: Art, at = scale) => { art.want(art.texture ? art.width * at * resolution : 1); return art.texture !== null; };
    const fixed = this.base ? [this.base, ...this.folding] : [];
    // the still drawing stays in use until all that moves is ready
    const close = !!cue && this.moving.length > 0 && (this.base?.pair.still.width ?? 0) * scale >= LIVELY_WIDTH;
    const lively = close && [...fixed, ...this.moving].map((l) => ask(l.pair.bare)).every(Boolean);
    let ready = true;
    for (const l of fixed) ready = (lively || ask(l.pair.still)) && ready;
    for (const l of this.containers) ready = ask(l.pair.still) && ready;
    if (this.lit) ready = ask(this.lit.art) && ready;
    if (!ready) return false;

    const origin = this.base ? use(this.base, lively).pivot : { x: 0, y: 0 };
    for (const f of this.folding) {
      const { out, back } = f.spec, folded = 1 - (out ? along(out, deployed) : 1) * (back ? 1 - along(back, deployed) : 1);
      const { stowed } = use(f, lively, origin);
      f.node.x += stowed.x * folded;
      f.node.y += stowed.y * folded;
      f.node.rotation = stowed.angle * folded;
    }
    const full = Math.ceil(load * this.containers.length - 1e-3); // the last one may be half empty
    this.containers.forEach((c, k) => { use(c, false, origin); c.node.visible = k < full; });
    if (this.lit && this.turning) {
      const { art, sprite } = this.lit;
      dress(sprite, art);
      this.turning.rotation = lightAngle + this.tilt;
      this.squashed.scale.y = art.flattening;
    }
    for (const m of this.moving) {
      m.node.visible = false;
      if (!cue || !(lively || (m.spec.engine && ask(m.pair.bare)))) continue;
      const { turn = 0, x = 0, stretch = 1, size = 1, alpha = 1 } = m.spec.pose(cue);
      if (alpha < 0.01) continue;
      m.node.visible = true;
      const { axis } = use(m, true, origin);
      m.node.x += x * Math.cos(axis);
      m.node.y += x * Math.sin(axis);
      m.node.rotation = turn;
      m.node.scale.set(stretch * size, size);
      m.node.alpha = alpha;
      if (m.spec.masked) m.node.mask = this.face();
    }
    if (this.growth) this.subject.visible = !this.growth.update(deployed, scale, ask);
    return true;
  }

  private face(): Graphics {
    return this.mask ??= this.middle.addChild(new Graphics().ellipse(0, 0, this.size, this.size * (this.lit?.art.flattening ?? 1)).fill(0xffffff));
  }
}

function layer(pair: Pair, carrier: Layer | null = null): Layer {
  const node = new Container(), sprite = node.addChild(new Sprite());
  return { node, sprite, pair, carrier, pivot: { x: 0, y: 0 } };
}

function dress(sprite: Sprite, art: Art): void {
  const texture = art.texture!;
  if (sprite.texture === texture) return;
  sprite.texture = texture;
  sprite.anchor.set(art.anchor.x, art.anchor.y);
  sprite.scale.set(art.width / texture.width);
}

/** Show one of the two textures of a layer, and put its pivot in its place: what carries it comes
 * before. `origin` is the centre of the drawing. */
function use(l: Layer, bare: boolean, origin?: { x: number; y: number }): Art {
  const art = bare ? l.pair.bare : l.pair.still, { x, y } = l.carrier?.pivot ?? origin ?? art.pivot;
  dress(l.sprite, art);
  l.pivot = art.pivot;
  l.node.position.set(l.pivot.x - x, l.pivot.y - y);
  return art;
}
