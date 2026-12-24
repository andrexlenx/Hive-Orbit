// The Orbit drawings, turned into textures for the map.
// PixiJS needs pixels: each drawing starts small and is redrawn sharper when it grows on screen.

import { Container, ImageSource, Sprite, Texture } from "pixi.js";
import type { Body } from "./protocol.ts";

const FILES = import.meta.glob<string>("./art/*.svg", { query: "?url", import: "default", eager: true });
const SIZES = [512, 1024, 2048]; // widths in pixels
/** Where the light comes from in the drawings, as an angle on screen: the upper left. */
const DRAWN_LIGHT = Math.atan2(-200, -180);

interface Drawing {
  file: string;
  size: number; // canvas units that match one unit of the node: a body radius or a ship length
  remove?: string[]; // parts that belong to the scene around the subject
  folding?: Folding[]; // parts that come out from under the subject
  cargo?: Part[]; // containers, in the order in which they fill the hold
  backwards?: boolean; // drawn with its nose to the left
}

/** A part with a texture of its own. */
interface Part { part: string }

/** A part that moves between the place it is drawn at and the one in its `data-stowed`. */
interface Folding extends Part {
  inside?: string; // the folding part that carries it
  from: number; // stretch of the deployment, from 0 to 1, in which it moves
  to: number;
}

// the legs reach the rock first, then the drill comes out; the other way round to leave
const LEGS = { from: 0, to: 0.5 }, DRILL = { from: 0.5, to: 1 }; // LEGS_OUT in physics/motion.py

const SHIPS: Record<string, Drawing> = {
  // ten containers of 0.4 units each. The two rows fill together, from the engines to the nose
  hauler: { file: "Hauler", size: 1220, remove: ["exhaust"],
    cargo: [1, 6, 2, 7, 3, 8, 4, 9, 5, 10].map((n) => ({ part: `cargo-${n}` })) },
  miner: { file: "Miner", size: 1220, remove: ["exhaust", "asteroid", "effects"], folding: [
    { part: "drill", ...DRILL },
    { part: "leg-port", ...LEGS }, { part: "leg-port-shin", inside: "leg-port", ...LEGS },
    { part: "leg-starboard", ...LEGS }, { part: "leg-starboard-shin", inside: "leg-starboard", ...LEGS },
  ] },
  // its nose is the side of the panels, sized by its length along the ring
  collector: { file: "DysonSegment", size: 760, remove: ["exhaust", "sun"], backwards: true, folding: [
    { part: "wing-up", from: 0, to: 1 }, { part: "wing-down", from: 0, to: 1 },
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
    case "station": return { file: "MegaStation", size: 1140 };
    case "asteroid": return ASTEROIDS[b.spectralClass ?? "C"]!;
    case "site": return null;
  }
}

/** What a texture shows: the drawing without its folding parts and its cargo, a planet without
 * its lighting, the lighting alone, or one of those parts alone. */
type Portion = "all" | "unlit" | "lighting" | Part;

const pixels = (text = "") => text.split(" ").map(parseFloat);

/** One portion of a drawing, at the sharpest size asked so far. */
class Art {
  texture: Texture | null = null;
  width = 1; // of the canvas of the drawing, or of the part alone
  anchor = { x: 0.5, y: 0.5 }; // the centre of the subject, or the pivot of the part
  pivot = { x: 0, y: 0 }; // the same point, in canvas units
  stowed = { x: 0, angle: 0 }; // how a folding part moves to go under the subject
  flattening = 1; // height over width of a planet squashed by its spin
  private svg: SVGSVGElement | null = null;
  private level = -1;
  private busy = false;
  private closed = false;
  private readonly textures: Texture[] = [];
  private readonly drawing: Drawing;
  private readonly portion: Portion;

  constructor(drawing: Drawing, portion: Portion) {
    this.drawing = drawing;
    this.portion = portion;
  }

  /** Ask for a texture at least `pixels` wide. The one at hand stays in use until it is ready. */
  want(pixels: number): void {
    const found = SIZES.findIndex((s) => s >= pixels), level = found < 0 ? SIZES.length - 1 : found;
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
    const svg = this.svg ??= await this.load();
    const height = Math.round(width * svg.viewBox.baseVal.height / svg.viewBox.baseVal.width);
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

  private async load(): Promise<SVGSVGElement> {
    const response = await fetch(FILES[`./art/${this.drawing.file}.svg`]!);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const svg = new DOMParser().parseFromString(await response.text(), "image/svg+xml").documentElement as unknown as SVGSVGElement;
    const part = (name: string) => svg.querySelector<SVGElement>(`[data-part="${name}"]`);
    const { width, height } = svg.viewBox.baseVal;
    const main = part("ship") ?? part("station") ?? part("globe") ?? part("asteroid");
    const [x = width / 2, y = height / 2] = pixels(main?.style.transformOrigin).filter(Number.isFinite);
    this.width = width;
    this.pivot = { x, y };
    this.anchor = { x: x / width, y: y / height };
    for (const name of ["background", ...this.drawing.remove ?? []]) part(name)?.remove();
    const alone = typeof this.portion === "object" ? part(this.portion.part) : null;
    for (const { part: name } of [...this.drawing.folding ?? [], ...this.drawing.cargo ?? []]) if (!part(name)?.contains(alone)) part(name)?.remove();
    if (alone) this.isolate(svg, alone);
    if (this.portion === "unlit") part("lighting")?.remove();
    if (this.portion === "lighting") {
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

  /** Leave only one part, on a canvas as large as the part. */
  private isolate(svg: SVGSVGElement, alone: SVGElement): void {
    for (let e: Element = alone; e !== svg; e = e.parentElement!) {
      for (const other of [...e.parentElement!.children]) if (other !== e && other.tagName !== "defs") other.remove();
    }
    const [x, y] = pixels(alone.style.transformOrigin);
    if (x && y) this.pivot = { x, y };
    const move = alone.dataset.stowed ?? "";
    this.stowed = {
      x: Number(/translateX\((.+)px\)/.exec(move)?.[1] ?? 0),
      angle: Number(/rotate\((.+)deg\)/.exec(move)?.[1] ?? 0) * Math.PI / 180,
    };
    document.body.append(svg); // the browser measures only what is in the page
    const box = (alone as SVGGElement).getBBox(), margin = 4; // for the strokes, that the box leaves out
    svg.remove();
    const width = box.width + 2 * margin, height = box.height + 2 * margin;
    svg.setAttribute("viewBox", `${box.x - margin} ${box.y - margin} ${width} ${height}`);
    this.width = width;
    this.anchor = { x: (this.pivot.x - box.x + margin) / width, y: (this.pivot.y - box.y + margin) / height };
  }
}

/** Owns the textures: every body or ship with the same drawing shares them. */
export class Gallery {
  private readonly arts = new Map<string, Art>();

  body(b: Body): Picture | null {
    const drawing = drawingOf(b);
    if (!drawing) return null;
    if (b.kind === "asteroid") {
      return new Picture(drawing.size, [], this.art(drawing, "all"), b.tilt, b.mirror);
    }
    if (b.kind === "planet" || b.kind === "moon") {
      return new Picture(drawing.size, [this.art(drawing, "unlit")], this.art(drawing, "lighting"));
    }
    return new Picture(drawing.size, [this.art(drawing, "all")]);
  }

  ship(hull: string): Picture | null {
    const drawing = SHIPS[hull];
    if (!drawing) return null;
    const picture = new Picture(drawing.size, [this.art(drawing, "all")]);
    for (const f of drawing.folding ?? []) picture.addFolding(f, this.art(drawing, f));
    for (const c of drawing.cargo ?? []) picture.addContainer(this.art(drawing, c));
    if (drawing.backwards) picture.node.rotation = Math.PI;
    return picture;
  }

  destroy(): void {
    for (const a of this.arts.values()) a.destroy();
  }

  private art(d: Drawing, portion: Portion): Art {
    const key = `${d.file}:${typeof portion === "object" ? portion.part : portion}`;
    let art = this.arts.get(key);
    if (!art) this.arts.set(key, art = new Art(d, portion));
    return art;
  }
}

/** A drawing in the scene. What is `lit` turns to face the star, the rest does not. */
export class Picture {
  readonly node = new Container();
  private readonly size: number;
  private readonly layers: { art: Art; sprite: Sprite }[] = [];
  private readonly turning: Container | null = null;
  private readonly squashed = new Container();
  private readonly lit: Art | null;
  private readonly folding: { spec: Folding; art: Art; node: Container; carrier: Art }[] = [];
  private readonly containers: { art: Art; sprite: Sprite }[] = [];
  private readonly tilt: number;

  constructor(size: number, still: Art[], lit: Art | null = null, tilt = 0, mirror = 1) {
    this.size = size;
    this.lit = lit;
    this.tilt = tilt;
    for (const art of still) this.node.addChild(this.layer(art));
    if (lit) {
      const sprite = this.layer(lit);
      sprite.rotation = -DRAWN_LIGHT; // the light now comes from the right
      const mirrored = new Container({ scale: { x: 1, y: mirror } });
      mirrored.addChild(sprite);
      this.turning = this.squashed.addChild(new Container());
      this.turning.addChild(mirrored);
      this.node.addChild(this.squashed);
    }
  }

  /** Add a part that moves, below the rest. What carries it must come first. */
  addFolding(spec: Folding, art: Art): void {
    const carrier = this.folding.find((f) => f.spec.part === spec.inside);
    const node = new Container();
    node.addChild(this.layer(art));
    if (carrier) carrier.node.addChild(node);
    else this.node.addChildAt(node, 0);
    this.folding.push({ spec, art, node, carrier: carrier?.art ?? this.layers[0]!.art });
  }

  /** Add a container, above the rest. */
  addContainer(art: Art): void {
    const sprite = this.node.addChild(this.layer(art));
    this.containers.push({ art, sprite });
  }

  /** `unit` is the length in pixels of a body radius or of a ship, `deployed` how far out the
   * folding parts are and `load` how full the hold is, from 0 to 1. Returns false while the drawing is not ready. */
  update(unit: number, resolution: number, lightAngle = 0, deployed = 0, load = 0): boolean {
    let ready = true;
    this.node.scale.set(unit / this.size);
    for (const { art, sprite } of this.layers) {
      // the width of the canvas is known only after the first texture: until then any size does
      art.want(art.texture ? art.width * unit / this.size * resolution : 1);
      if (!art.texture) { ready = false; continue; }
      if (sprite.texture !== art.texture) {
        sprite.texture = art.texture;
        sprite.anchor.set(art.anchor.x, art.anchor.y);
        sprite.scale.set(art.width / art.texture.width);
      }
    }
    if (this.turning) {
      this.turning.rotation = lightAngle + this.tilt;
      this.squashed.scale.y = this.lit!.flattening;
    }
    for (const { spec, art, node, carrier } of this.folding) {
      const t = Math.min(Math.max((deployed - spec.from) / (spec.to - spec.from), 0), 1);
      const folded = 1 - t * t * (3 - 2 * t); // starts and stops gently
      node.position.set(art.pivot.x - carrier.pivot.x + art.stowed.x * folded, art.pivot.y - carrier.pivot.y);
      node.rotation = art.stowed.angle * folded;
    }
    const full = Math.ceil(load * this.containers.length - 1e-3); // the last one may be half empty
    this.containers.forEach(({ art, sprite }, k) => {
      const { pivot } = this.layers[0]!.art;
      sprite.position.set(art.pivot.x - pivot.x, art.pivot.y - pivot.y);
      sprite.visible = k < full;
    });
    return ready;
  }

  private layer(art: Art): Sprite {
    const sprite = new Sprite();
    this.layers.push({ art, sprite });
    return sprite;
  }
}
