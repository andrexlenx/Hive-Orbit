// The ships and the stations, by kind. Closed, it leaves a column with the icons and how many there are.

import { memo, useState } from "react";
import { useI18n } from "../i18n/index.ts";
import { SHIP_STATUS, type RingState } from "../protocol.ts";
import type { Frame, Selection, World } from "../world.ts";
import { Arrow, FleetIcon, type Group } from "./icons.tsx";
import { STATION_COLOR, stationBodies } from "./stations.ts";

const GROUPS: Group[] = ["station", "founder", "miner", "hauler", "collector"];

interface Item { key: string; type: "body" | "ship"; id: number; name: string; note: string; color?: string | undefined; alarm?: boolean }

export function Fleet({ world, frame, ring, selection, open, onOpen, onSelect, onShowAll }: {
  world: World; frame: Frame; ring: RingState | null; selection: Selection; open: boolean; onOpen: (open: boolean) => void;
  onSelect: (s: Selection) => void; onShowAll: () => void;
}) {
  const { t, number, bodyName, shipName } = useI18n();
  const [expanded, setExpanded] = useState<Record<Group, boolean>>({ station: true, founder: false, miner: false, hauler: false, collector: false });
  const { init } = world, stations = stationBodies(init);
  const items: Record<Group, Item[]> = { station: [], founder: [], miner: [], hauler: [], collector: [] };
  stations.forEach((id, k) => items.station.push({ key: `body ${id}`, type: "body", id, name: bodyName(init.bodies[id]!.name), note: t.levelShort(number(init.bodies[id]!.level ?? 1)), color: STATION_COLOR[k] }));
  const slots = new Map(ring?.slots.flatMap((s, k) => (s ? [[s[0], { slot: k, builder: s[1] }]] : [])));
  for (const s of frame.ships) {
    const hull = init.ships[s.id]?.hull;
    if (s.status === SHIP_STATUS.lost || !(hull === "miner" || hull === "hauler" || hull === "collector" || hull === "founder")) continue;
    const place = slots.get(s.id), alarm = s.status === SHIP_STATUS.derelict;
    items[hull].push({
      key: `ship ${s.id}`, type: "ship", id: s.id, name: shipName(hull, s.id), alarm,
      note: alarm ? t.shortDerelict : place ? t.slotShort(number(place.slot + 1)) : s.state ? t.shortStates[s.state] : "",
      color: place && STATION_COLOR[stations.indexOf(place.builder)],
    });
  }
  const groups = GROUPS.filter((g) => items[g].length > 0);
  const isSelected = (i: Pick<Item, "type" | "id">) => selection?.type === i.type && selection.id === i.id;
  const pick = (i: Item) => onSelect(isSelected(i) ? null : { type: i.type, id: i.id });

  if (!open) {
    return (
      <section className="card fleet closed" aria-label={t.fleet}>
        <button className="quiet square" aria-label={t.openFleet} title={t.openFleet} aria-expanded={false} onClick={() => onOpen(true)}><Arrow to="right" /></button>
        {groups.map((g) => (
          <button key={g} className="quiet" aria-label={`${t.groups[g]}, ${number(items[g].length)}`} title={t.groups[g]}
            onClick={() => { setExpanded({ ...expanded, [g]: true }); onOpen(true); }}>
            <FleetIcon group={g} size={24} /><span>{number(items[g].length)}</span>
          </button>
        ))}
      </section>
    );
  }
  return (
    <section className="card fleet" aria-label={t.fleet}>
      <header>
        <h2>{t.fleet}</h2>
        <button className="small" onClick={onShowAll}>{t.showAll}</button>
        <button className="quiet square" aria-label={t.closeFleet} title={t.closeFleet} aria-expanded={true} onClick={() => onOpen(false)}><Arrow to="left" /></button>
      </header>
      <div className="groups">
        {groups.map((g) => {
          const list = items[g], only = list.length === 1 ? list[0]! : null; // nothing to expand: it is selected at once
          return (
            <div key={g}>
              <button className="quiet group" aria-expanded={only ? undefined : expanded[g]} aria-pressed={only ? isSelected(only) : undefined}
                onClick={() => (only ? pick(only) : setExpanded({ ...expanded, [g]: !expanded[g] }))}>
                <FleetIcon group={g} size={22} />
                <span>{only ? only.name : t.groups[g]}</span>
                {!only && <><span className="muted">{number(list.length)}</span><Arrow to={expanded[g] ? "down" : "right"} size={12} /></>}
              </button>
              {!only && expanded[g] && (
                <ul>{list.map(({ key, ...i }) => <Row key={key} {...i} selected={isSelected(i)} onPick={onSelect} />)}</ul>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}

const Row = memo(function Row({ type, id, name, note, color, alarm, selected, onPick }: Omit<Item, "key"> & { selected: boolean; onPick: (s: Selection) => void }) {
  return (
    <li>
      <button className="quiet" aria-pressed={selected} onClick={() => onPick(selected ? null : { type, id })}>
        {color && <span className="swatch" style={{ background: color }} />}
        <span>{name}</span><span className={alarm ? "note warning" : "note"}>{note}</span>
      </button>
    </li>
  );
});
