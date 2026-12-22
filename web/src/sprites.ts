// The Orbit drawings, turned into textures for the map.
// PixiJS needs pixels: each drawing starts small and is redrawn sharper when it grows on screen.

import { Container, ImageSource, Sprite, Texture } from "pixi.js";
import type { Body } from "./protocol.ts";

const FILES = import.meta.glob<string>("./art/*.svg", { query: "?url", import: "default", eager: true });
const SIZES = [512, 1024, 2048]; // widths in pixels
/** Where the light comes from in the drawings, as an angle on screen: the upper left. */
const DRAWN_LIGHT = Math.atan2(-200, -180);
/** How far the wings of a Dyson segment turn to fold (see art/README.md). */
const WING_FOLD = 92.8 * Math.PI / 180;

interface Drawing {
  file: string;
  size: number; // canvas units that match one unit of the node: a body radius or a ship length
  remove?: string[]; // parts that belong to the scene around the subject
}

/** What to draw of a drawing: everything, everything without some parts, or one part alone. */
type Cut = { without?: string[]; only?: string };

const SHIPS: Record<string, Drawing> = {
  hauler: { file: "Hauler", size: 1220, remove: ["exhaust"] },
  miner: { file: "Miner", size: 1220, remove: ["exhaust", "asteroid", "effects"] },
};
const COLLECTOR: Drawing = { file: "DysonSegment", size: 760, remove: ["exhaust", "sun"] };
// long asteroids reach the edge of their contact circle only with the tips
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
  }
}

/** One drawing, or a cut of it, at the sharpest size asked so far. */
class Art {
  texture: Texture | null = null;
  width = 1; // of the canvas of the drawing
  anchor = { x: 0.5, y: 0.5 }; // the centre of the subject, or the pivot of a part cut alone
  offset = { x: 0, y: 0 }; // from the centre of the subject to that pivot, in canvas units
  flattening = 1; // height over width of a planet squashed by its spin
  private svg: SVGSVGElement | null = null;
  private level = -1;
  private busy = false;
  private closed = false;
  private readonly textures: Texture[] = [];
  private readonly drawing: Drawing;
  private readonly cut: Cut;

  constructor(drawing: Drawing, cut: Cut) {
    this.drawing = drawing;
    this.cut = cut;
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
    const pivot = (e: SVGElement | null): [number, number] => {
      const [x, y] = (e?.style.transformOrigin ?? "").split(" ").map(parseFloat);
      return x && y ? [x, y] : [width / 2, height / 2];
    };
    const alone = this.cut.only ? part(this.cut.only) : null;
    const [cx, cy] = pivot(main), [x, y] = pivot(alone ?? main);
    this.width = width;
    this.anchor = { x: x / width, y: y / height };
    this.offset = { x: x - cx, y: y - cy };
    for (const name of ["background", ...this.drawing.remove ?? [], ...this.cut.without ?? []]) part(name)?.remove();
    if (alone) {
      // the light is drawn on a round planet, turned, and only then squashed with it
      const squashed = main?.querySelector<SVGElement>(':scope > g[transform*="scale"]');
      const ratio = /scale\(1,\s*([\d.]+)\)/.exec(squashed?.getAttribute("transform") ?? "")?.[1];
      if (squashed && ratio) {
        this.flattening = Number(ratio);
        squashed.removeAttribute("transform");
      }
      for (let e: Element = alone; e !== svg && e.parentElement; e = e.parentElement) {
        for (const sibling of [...e.parentElement.children]) if (sibling !== e && sibling.tagName !== "defs") sibling.remove();
      }
    }
    return svg;
  }
}

/** Owns the textures: every body or ship with the same drawing shares them. */
export class Gallery {
  private readonly arts = new Map<string, Art>();

  body(b: Body): Picture | null {
    const drawing = drawingOf(b);
    if (!drawing) return null;
    if (b.kind === "asteroid") {
      const seed = b.shapeSeed ?? 0; // two asteroids of the same class do not look the same
      return new Picture(drawing.size, [], { lit: this.art(drawing), tilt: (seed % 101) / 100 - 0.5, mirror: seed % 2 ? 1 : -1 });
    }
    if (b.kind === "planet" || b.kind === "moon") {
      return new Picture(drawing.size, [this.art(drawing, { without: ["lighting"] })], { lit: this.art(drawing, { only: "lighting" }) });
    }
    return new Picture(drawing.size, [this.art(drawing)]);
  }

  ship(hull: string): Picture | null {
    if (hull === "collector") {
      const wings = [this.art(COLLECTOR, { only: "wing-up" }), this.art(COLLECTOR, { only: "wing-down" })];
      const picture = new Picture(COLLECTOR.size, [...wings, this.art(COLLECTOR, { without: ["wing-up", "wing-down"] })], { folding: true });
      picture.node.rotation = Math.PI; // drawn with its panels, which are its nose, to the left
      return picture;
    }
    const drawing = SHIPS[hull];
    return drawing ? new Picture(drawing.size, [this.art(drawing)]) : null;
  }

  destroy(): void {
    for (const a of this.arts.values()) a.destroy();
  }

  private art(d: Drawing, cut: Cut = {}): Art {
    const key = `${d.file}:${cut.only ?? ""}:${cut.without ?? ""}`;
    let art = this.arts.get(key);
    if (!art) this.arts.set(key, art = new Art(d, cut));
    return art;
  }
}

interface PictureOptions {
  lit?: Art; // turns to face the star
  tilt?: number; // of the lit layer, in radians
  mirror?: 1 | -1;
  folding?: boolean; // the first two layers are wings that turn as they open
}

/** What changes from frame to frame. */
export interface Pose { lightAngle?: number; opening?: number }

/** A drawing in the scene, made of one or more layers. */
export class Picture {
  readonly node = new Container();
  private readonly size: number;
  private readonly layers: { art: Art; sprite: Sprite }[] = [];
  private readonly turning: Container | null = null;
  private readonly squashed = new Container();
  private readonly lit: Art | undefined;
  private readonly tilt: number;
  private readonly folding: boolean;

  constructor(size: number, still: Art[], { lit, tilt = 0, mirror = 1, folding = false }: PictureOptions = {}) {
    this.size = size;
    this.lit = lit;
    this.tilt = tilt;
    this.folding = folding;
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

  /** `unit` is the length in pixels of a body radius or of a ship. Returns false while the
   * drawing is not ready. */
  update(unit: number, resolution: number, { lightAngle = 0, opening = 1 }: Pose = {}): boolean {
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
        sprite.position.set(art.offset.x, art.offset.y);
      }
    }
    if (this.folding) {
      const fold = (1 - opening) * WING_FOLD;
      this.layers[0]!.sprite.rotation = fold;
      this.layers[1]!.sprite.rotation = -fold;
    }
    if (this.turning) {
      this.turning.rotation = lightAngle + this.tilt;
      this.squashed.scale.y = this.lit!.flattening;
    }
    return ready;
  }

  private layer(art: Art): Sprite {
    const sprite = new Sprite();
    this.layers.push({ art, sprite });
    return sprite;
  }
}
