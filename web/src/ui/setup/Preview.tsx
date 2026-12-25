// The world of the setup page: a map of it, and what the tab beside it is about.

import { memo } from "react";
import { useI18n } from "../../i18n/index.ts";
import { orbitPoint, type Point } from "../../orbits.ts";
import { beltMaterial, numberOf, parameter, settingOf, type Tab } from "../../parameters.ts";
import type { Setup, WorldInfo } from "../../protocol.ts";
import { mostSlots } from "../../setup.ts";
import { FleetIcon, fleetIcon } from "../icons.tsx";
import { CLASSES, CLASS_COLOR } from "./Asteroids.tsx";

const HALF = 200; // of the side of the drawing
const REACH = 186; // from the centre to the farthest thing
const COLLECTOR = 0.76; // length of an open one along the ring, in units: as DYSON_SEGMENT_LENGTH in scene.ts
const CLOSE_UP = 12; // units that the close up shows
const EDGE = 0.95; // where a new station goes, in comparison with the inner edge of the belt: about there
const MATERIAL_COLOR = { metal: CLASS_COLOR.M, silicate: CLASS_COLOR.S };

export function Preview({ world, setup, tab }: { world: WorldInfo; setup: Setup; tab: Exclude<Tab, "advanced"> }) {
  const { t } = useI18n(), founding = settingOf(world, setup.settings, "stations.founding") === true;
  const more = founding ? numberOf(world, setup.settings, "stations.most_stations") - setup.stations : 0;
  return (
    <section className="card preview">
      <h2>{t.setup.preview}</h2>
      <WorldMap world={world} settings={setup.settings} stations={setup.stations} slots={setup.slots} founding={tab === "stations" && more > 0} />
      {tab === "general" ? <CloseUp world={world} setup={setup} />
        : tab === "stations" ? <StationsAhead world={world} setup={setup} more={more} />
          : <Material world={world} setup={setup} />}
    </section>
  );
}

/** Always the same number, between 0 and 1, for the same place in the list. */
const chance = (k: number): number => {
  const x = Math.sin(k * 127.1 + 11.7) * 43758.5453;
  return x - Math.floor(x);
};

type PreviewBody = WorldInfo["bodies"][number];
const orbitOf = (b: PreviewBody) => ({ ...b.orbit!, n: 1 });

/** Not to scale where it would not show: small things have a minimum size, and stations stand beside their planet. */
const WorldMap = memo(function WorldMap({ world, settings, stations, slots, founding }: {
  world: WorldInfo; settings: Setup["settings"]; stations: number; slots: number; founding: boolean;
}) {
  const { t } = useI18n();
  const star = world.bodies.find((b) => b.kind === "star")!;
  const aroundStar = world.bodies.filter((b) => b.parent === star.name);
  const farthest = Math.max(...aroundStar.map((b) => b.orbit!.a * (1 + b.orbit!.e)), ...world.belts.map((b) => b[1]));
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
  const count = Math.floor(numberOf(world, settings, "asteroids.count") / world.belts.length), largest = "asteroids.largest";
  const size = Math.min(1, f) * (numberOf(world, settings, largest) / (parameter(world, largest).value as number));
  const shares = CLASSES.map((c) => numberOf(world, settings, `asteroids.${c.toLowerCase()}.share`)), whole = shares.reduce((x, y) => x + y, 0);
  const asteroids = world.belts.flatMap(([near, far], j) => Array.from({ length: count }, (_, i) => {
    const k = 1000 * j + i, r = Math.sqrt(near ** 2 + chance(k) * (far ** 2 - near ** 2)), a = 2 * Math.PI * chance(k + 0.3);
    let left = chance(k + 0.6) * whole;
    const kind = CLASSES.find((_, c) => (left -= shares[c]!) <= 0) ?? "C";
    return { ...place({ x: r * Math.cos(a), y: r * Math.sin(a) }), r: Math.min(4, 0.9 + 1.3 * chance(k + 0.8) * size), color: CLASS_COLOR[kind] };
  }));
  return (
    <svg className="world-map" role="img" aria-label={t.setup.map} viewBox={`0 0 ${2 * HALF} ${2 * HALF}`}>
      {asteroids.map((a, k) => <circle key={k} cx={a.x} cy={a.y} r={a.r} fill={a.color} />)}
      {aroundStar.filter((b) => b.kind === "planet" || b.name === world.bodies.find((x) => x.kind === "station")?.name).map((b) => {
        const points = Array.from({ length: 90 }, (_, k) => place(orbitPoint(orbitOf(b), (k * Math.PI) / 45)));
        return <polygon key={b.name} points={points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ")} fill="none" stroke="#22d3ee" strokeOpacity="0.35" />;
      })}
      {founding && <circle cx={HALF} cy={HALF} r={Math.min(...world.belts.map(([near]) => near)) * EDGE * f} fill="none" stroke="#ffffff" strokeOpacity="0.65" strokeDasharray="4 5" />}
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
function CloseUp({ world, setup }: { world: WorldInfo; setup: Setup }) {
  const { t, number, exact } = useI18n();
  const most = mostSlots(world, setup.worldScale), unit = (2 * HALF) / CLOSE_UP;
  const gap = (2 * Math.PI * world.ringRadius * setup.worldScale) / setup.slots; // between two slots, in units
  const scale = exact(setup.worldScale);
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

/** How many stations there are at the start, and how many can come. */
function StationsAhead({ world, setup, more }: { world: WorldInfo; setup: Setup; more: number }) {
  const { t, number } = useI18n(), s = t.setup.founding, level = numberOf(world, setup.settings, "stations.first_level");
  return (
    <ul className="ahead">
      <li><FleetIcon group="station" />{s.start(number(setup.stations), setup.stations === 1, number(level))}</li>
      {more > 0 && <li><svg aria-hidden="true" width="20" height="4" viewBox="0 0 20 4"><path d="M0 2H20" stroke="#ffffff" strokeWidth="1.5" strokeDasharray="4 4" /></svg>{s.more(number(more))}</li>}
    </ul>
  );
}

/** What the belt holds, in comparison with what the ring takes. */
function Material({ world, setup }: { world: WorldInfo; setup: Setup }) {
  const { t, number } = useI18n(), s = t.setup.asteroids, belt = beltMaterial(world, setup.settings), ore = belt.metal + belt.silicate;
  return (
    <div className="material">
      <header><h3>{s.material}</h3><small className="muted">{s.estimate}</small></header>
      {(["metal", "silicate"] as const).map((k) => {
        const needed = setup.slots * numberOf(world, setup.settings, `stations.costs.collector.${k}`), rings = number(belt[k] / needed, 1), slots = number(setup.slots);
        return (
          <div key={k} className="level">
            <span>{t[k]}</span><span>{number(belt[k])}</span>
            <div><div style={{ width: `${(100 * belt[k]) / ore}%`, background: MATERIAL_COLOR[k] }} /></div>
            <small className="muted">{needed === 0 ? s.unused : belt[k] >= needed ? s.enough(rings, slots) : s.short(rings, slots)}</small>
          </div>
        );
      })}
    </div>
  );
}
