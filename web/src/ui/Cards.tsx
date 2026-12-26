// Windows about a ship, a station or another body. One follows the selection; those with the pin
// stay, in a column beside the fleet or where the person drags them.

import { useEffect, useRef, useState, type PointerEvent, type ReactNode } from "react";
import { useI18n, type I18n } from "../i18n/index.ts";
import { SHIP_STATUS, type RingState } from "../protocol.ts";
import { shipStatus } from "../text.ts";
import type { Frame, Selection, World } from "../world.ts";
import { CrossIcon, FleetIcon, PinIcon, type Group } from "./icons.tsx";

export type Thing = NonNullable<Selection>;
export const same = (a: Selection, b: Selection): boolean => a?.type === b?.type && a?.id === b?.id;
const keyOf = (x: Thing): string => `${x.type} ${x.id}`;
const LOW_ENERGY = 0.2;

interface Position { left: number; top: number }

export function Cards({ world, frame, ring, selection, pins, following, onPins, onSelect, onFollow }: {
  world: World; frame: Frame; ring: RingState | null; selection: Selection; pins: Thing[]; following: boolean;
  onPins: (pins: Thing[]) => void; onSelect: (s: Selection) => void; onFollow: (x: Thing) => void;
}) {
  const [moved, setMoved] = useState<Record<string, Position>>({});
  const drag = useRef<{ key: string; x: number; y: number } | null>(null); // from the corner of the card to the pointer
  const area = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const listeners = new AbortController(), options = { signal: listeners.signal };
    window.addEventListener("pointermove", (e) => {
      const d = drag.current, box = area.current?.getBoundingClientRect();
      if (!d || !box) return;
      // the header stays within reach
      const left = Math.min(Math.max(e.clientX - box.left - d.x, 0), box.width - 80), top = Math.min(Math.max(e.clientY - box.top - d.y, 0), box.height - 40);
      setMoved((m) => ({ ...m, [d.key]: { left, top } }));
    }, options);
    for (const end of ["pointerup", "pointercancel"] as const) window.addEventListener(end, () => { drag.current = null; }, options);
    return () => listeners.abort();
  }, []);

  const card = (x: Thing) => {
    const key = keyOf(x), pinned = pins.some((p) => same(p, x)), place = moved[key];
    const forget = () => setMoved(({ [key]: _, ...others }) => others);
    return (
      <Card key={key} thing={x} world={world} frame={frame} ring={ring} pinned={pinned} selected={same(x, selection)}
        following={following && same(x, selection)} place={place}
        onPin={() => onPins(pinned ? pins.filter((p) => !same(p, x)) : [...pins, x])}
        onClose={() => { onPins(pins.filter((p) => !same(p, x))); if (same(x, selection)) onSelect(null); forget(); }}
        onFollow={() => onFollow(x)}
        onGrab={(e) => {
          if ((e.target as Element).closest("button")) return;
          const box = e.currentTarget.parentElement!.getBoundingClientRect();
          drag.current = { key, x: e.clientX - box.left, y: e.clientY - box.top };
        }} />
    );
  };
  const free = selection && !pins.some((p) => same(p, selection)) ? [selection] : [];
  return (
    <div ref={area} className="cards">
      <div className="pins">{pins.filter((x) => !moved[keyOf(x)]).map(card)}</div>
      {[...pins, ...free].filter((x) => moved[keyOf(x)]).map(card)}
      <div className="focus">{free.filter((x) => !moved[keyOf(x)]).map(card)}</div>
    </div>
  );
}

function Card({ thing, world, frame, ring, pinned, selected, following, place, onPin, onClose, onFollow, onGrab }: {
  thing: Thing; world: World; frame: Frame; ring: RingState | null; pinned: boolean; selected: boolean; following: boolean;
  place: Position | undefined; onPin: () => void; onClose: () => void; onFollow: () => void; onGrab: (e: PointerEvent<HTMLElement>) => void;
}) {
  const i18n = useI18n(), { t, percent } = i18n;
  const about = thing.type === "body" ? aboutBody(thing.id, world, frame, ring, i18n) : aboutShip(thing.id, world, frame, ring, i18n);
  if (!about) return null;
  return (
    <section className={selected ? "card thing selected" : "card thing"} aria-label={about.title} style={place && { position: "absolute", ...place }}>
      <header onPointerDown={onGrab}>
        {about.icon && <FleetIcon group={about.icon} />}
        <h2>{about.title}</h2>
        <button className="quiet square" aria-label={pinned ? t.unpin : t.pin} title={pinned ? t.unpin : t.pin} aria-pressed={pinned} onClick={onPin}><PinIcon filled={pinned} /></button>
        <button className="quiet square" aria-label={t.close} title={t.close} data-sound="close" onClick={onClose}><CrossIcon /></button>
      </header>
      <dl>{about.rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      {about.bars.map(([k, share, color]) => (
        <div key={k} className="level">
          <span>{k}</span><span>{percent(share)}</span>
          <div><div style={{ width: `${100 * share}%`, background: color }} /></div>
        </div>
      ))}
      <button className="small" onClick={onFollow} disabled={following}>{following ? t.following : t.zoomAndFollow}</button>
    </section>
  );
}

interface About { title: string; icon?: Group; rows: [string, ReactNode][]; bars: [string, number, string][] }

function aboutBody(id: number, world: World, frame: Frame, ring: RingState | null, { t, number, percent, bodyName }: I18n): About | null {
  const { init } = world, b = init.bodies[id], p = frame.bodies[id];
  if (!b || !p) return null;
  const rows: About["rows"] = [], title = bodyName(b.name), station = frame.stations.find((s) => s.body === id);
  if (station) {
    const count = (status: number) => number(frame.ships.filter((s) => s.parkedAt === id && s.status === status).length);
    const level = b.level ?? 1, next = t.levelShort(number(level + 1));
    const what = (x: string) => (x === "upgrade" ? next : t.hulls[x] ?? x);
    rows.push([t.level, number(level)], [t.metal, number(station.metal, 1)], [t.silicate, number(station.silicate, 1)], [t.storedEnergy, number(station.energy, 1)],
      [t.waitingShips, count(SHIP_STATUS.parked)], [t.dockedShips, count(SHIP_STATUS.docked)]);
    if (station.works.length) rows.push([t.building, station.works.map(([x, done], k) => <div key={k}>{what(x)}, {percent(done)}</div>)]);
    if (station.refit !== null) rows.push([t.refit, `${next}, ${percent(station.refit)}`]);
    else if (station.goal) rows.push([t.nextShip, what(station.goal)]);
    if (ring) rows.push([t.collectorsBuilt, number(ring.slots.filter((s) => s?.[1] === id).length)]);
    return { title, icon: "station", rows, bars: [] };
  }
  rows.push([t.kind, t.kinds[b.kind]]);
  if (b.spectralClass) rows.push([t.spectralClass, t.spectralClasses[b.spectralClass]]);
  rows.push([t.radius, t.units(number(b.radius, 1))]);
  const beacon = world.beacons.get(id), mark = world.marks.get(id);
  const ago = (tick: number) => t.ticksAgo(number(Math.max(0, Math.floor(frame.tick) - tick)));
  if (beacon) {
    rows.push([t.grade, percent(beacon.grade)], [t.remaining, percent(beacon.remaining)], [t.waitingCargo, number(beacon.waiting, 1)],
      [t.beaconAge, ago(beacon.tick)]);
  }
  if (mark !== undefined) rows.push([t.markAge, ago(mark)]);
  const parent = init.bodies[b.parent], q = frame.bodies[b.parent];
  if (b.orbit && parent && q) {
    rows.push([t.orbits, bodyName(parent.name)], [t.distance, t.units(number(Math.hypot(p.x - q.x, p.y - q.y), 1))],
      [t.eccentricity, number(b.orbit.e, 2)], [t.period, t.ticks(number(2 * Math.PI / Math.abs(b.orbit.n)))]);
  }
  return { title, rows, bars: [] };
}

function aboutShip(id: number, world: World, frame: Frame, ring: RingState | null, i18n: I18n): About | null {
  const { t, number, bodyName, shipName } = i18n, { init } = world;
  const s = frame.ships.find((k) => k.id === id), info = init.ships[id];
  if (!s || !info) return null;
  const collector = info.hull === "collector", rows: About["rows"] = [[t.status, shipStatus(s, init, i18n)]];
  if (s.state && !collector) rows.push([t.task, t.states[s.state]]);
  if (s.route) {
    const { ringSlot, partner, target, arrival } = s.route;
    rows.push(
      [t.destination, ringSlot >= 0 ? t.ringSlot(number(ringSlot + 1)) : partner >= 0 ? shipName(init.ships[partner]?.hull ?? "", partner) : bodyName(init.bodies[target]?.name ?? "")],
      [t.arrivesIn, t.ticks(number(Math.max(0, Math.ceil(arrival - frame.tick))))],
    );
  }
  const slot = ring?.slots.findIndex((x) => x?.[0] === id) ?? -1, held = ring?.slots[slot];
  if (held) {
    rows.push([t.slot, number(slot + 1)]);
    if (held[1] >= 0) rows.push([t.builtBy, bodyName(init.bodies[held[1]]?.name ?? "")]);
    if (held[2] >= 0) rows.push([t.installedAt, t.atTick(number(held[2]))]);
  }
  if (s.status !== SHIP_STATUS.installed) rows.push([t.velocity, t.unitsPerTick(number(s.speed, 2))]);
  const bars: About["bars"] = [[t.energy, s.energy, s.energy < LOW_ENERGY ? "var(--orange)" : "var(--accent)"]];
  if (!collector && info.hull !== "founder") bars.push([t.load, s.load, "var(--warning)"]);
  const icon = ["miner", "hauler", "collector", "founder"].includes(info.hull) ? info.hull as Group : undefined;
  return { title: shipName(info.hull, id), ...(icon && { icon }), rows, bars };
}
