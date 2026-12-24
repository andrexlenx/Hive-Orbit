// The world of the setup page: a map of it, and how close the slots of its ring are.

import { memo } from "react";
import { useI18n } from "../i18n/index.ts";
import { orbitPoint, type Point } from "../orbits.ts";
import type { Setup, WorldInfo } from "../protocol.ts";
import { mostSlots } from "../setup.ts";
import { fleetIcon } from "./icons.tsx";

const HALF = 200; // of the side of the drawing
const REACH = 186; // from the centre to the farthest thing
const COLLECTOR = 0.76; // length of an open one along the ring, in units: as DYSON_SEGMENT_LENGTH in scene.ts
const CLOSE_UP = 12; // units that the close up shows
const ASTEROID_COLOR = { C: "#7b8494", S: "#b58a63", M: "#a9b7c6" } as const;

/** Always the same number, between 0 and 1, for the same place in the list. */
const chance = (k: number): number => {
  const x = Math.sin(k * 127.1 + 11.7) * 43758.5453;
  return x - Math.floor(x);
};

type PreviewBody = WorldInfo["bodies"][number];
const orbitOf = (b: PreviewBody) => ({ ...b.orbit!, n: 1 });

/** Not to scale where it would not show: small things have a minimum size, and stations stand beside their planet. */
export const WorldMap = memo(function WorldMap({ world, stations, slots }: { world: WorldInfo; stations: number; slots: number }) {
  const { t } = useI18n();
  const star = world.bodies.find((b) => b.kind === "star")!;
  const aroundStar = world.bodies.filter((b) => b.parent === star.name);
  const farthest = Math.max(...aroundStar.map((b) => b.orbit!.a * (1 + b.orbit!.e)), ...world.belts.map((b) => b.a[1]));
  const f = REACH / farthest;
  const place = (p: Point): Point => ({ x: HALF + p.x * f, y: HALF - p.y * f });
  const start = (b: PreviewBody): Point => orbitPoint(orbitOf(b), b.orbit!.m0);
  const planets = aroundStar.filter((b) => b.kind === "planet");
  const built = world.bodies.filter((b) => b.kind === "station").slice(0, stations).map((b) => {
    const own = start(b), parent = planets.find((p) => p.name === b.parent);
    if (!parent) return place(own);
    const c = place(start(parent)), d = 13 / Math.hypot(own.x, own.y);
    return { x: c.x + own.x * d, y: c.y - own.y * d };
  });
  const ring = Math.max(world.ringRadius * f, 16), sun = Math.max(star.radius * f * 0.9, 7), pitch = (2 * Math.PI * ring) / slots;
  const mark = Math.max(pitch * 0.75, 0.35);
  const asteroids = world.belts.flatMap((belt, j) => Array.from({ length: belt.count }, (_, i) => {
    const k = 1000 * j + i, [near, far] = belt.a, r = Math.sqrt(near ** 2 + chance(k) * (far ** 2 - near ** 2)), a = 2 * Math.PI * chance(k + 0.3);
    let left = chance(k + 0.6) * Object.values(belt.classes).reduce((x, y) => x + y, 0);
    const kind = (Object.keys(belt.classes) as (keyof typeof ASTEROID_COLOR)[]).find((c) => (left -= belt.classes[c]) <= 0) ?? "C";
    return { ...place({ x: r * Math.cos(a), y: r * Math.sin(a) }), r: 0.9 + 1.3 * chance(k + 0.8) * Math.min(1, f), color: ASTEROID_COLOR[kind] };
  }));
  return (
    <svg className="world-map" role="img" aria-label={t.setup.map} viewBox={`0 0 ${2 * HALF} ${2 * HALF}`}>
      {asteroids.map((a, k) => <circle key={k} cx={a.x} cy={a.y} r={a.r} fill={a.color} />)}
      {aroundStar.filter((b) => b.kind === "planet" || b.name === world.bodies.find((x) => x.kind === "station")?.name).map((b) => {
        const points = Array.from({ length: 90 }, (_, k) => place(orbitPoint(orbitOf(b), (k * Math.PI) / 45)));
        return <polygon key={b.name} points={points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ")} fill="none" stroke="#22d3ee" strokeOpacity="0.35" />;
      })}
      {planets.map((b) => { const p = place(start(b)); return <circle key={b.name} cx={p.x} cy={p.y} r={Math.max(3, b.radius * 0.75)} fill={b.color ?? "#b3b0a6"} />; })}
      <circle cx={HALF} cy={HALF} r={ring} fill="none" stroke="#7ff6ff" strokeWidth="3" strokeDasharray={`${mark} ${Math.max(pitch - mark, 0)}`} />
      <circle cx={HALF} cy={HALF} r={sun} fill="#ffc23d" />
      {built.map((p, k) => (
        <g key={k} transform={`translate(${p.x - 9} ${p.y - 9}) scale(.75)`} fill="#060d1f" stroke="#ffffff" strokeWidth="2" strokeLinejoin="round">{fleetIcon("station")}</g>
      ))}
    </svg>
  );
});

/** Some collectors in their slots, in proportion. */
export function CloseUp({ world, setup }: { world: WorldInfo; setup: Setup }) {
  const { t, number } = useI18n();
  const most = mostSlots(world, setup.worldScale), unit = (2 * HALF) / CLOSE_UP;
  const gap = (2 * Math.PI * world.ringRadius * setup.worldScale) / setup.slots; // between two slots, in units
  const scale = number(setup.worldScale, Number.isInteger(setup.worldScale) ? 0 : 1);
  return (
    <div className="close-up">
      <span className="muted">{t.setup.closeUp}</span>
      <svg role="img" aria-label={t.setup.closeUpLabel} viewBox={`0 0 ${2 * HALF} 46`}>
        <path d={`M0 23H${2 * HALF}`} stroke="#22d3ee" strokeOpacity="0.35" />
        {Array.from({ length: Math.ceil(CLOSE_UP / gap) }, (_, k) => (
          <rect key={k} x={(k * gap + 0.04) * unit} y="13" width={COLLECTOR * unit} height="20" rx="1.5" fill="#1d4f8f" stroke="#7ff6ff" />
        ))}
      </svg>
      <p>{setup.slots >= most ? t.setup.full(scale) : t.setup.spacing(number(gap / world.slotPitch, 1), scale, number(most))}</p>
    </div>
  );
}
