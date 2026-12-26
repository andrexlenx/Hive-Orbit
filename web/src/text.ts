// Sentences about ships, messages and notices, in the language of the interface.

import type { I18n } from "./i18n/index.ts";
import { SHIP_STATUS, type Content, type Init, type ServerError, type WorldEvent } from "./protocol.ts";
import type { DrawnShip, Selection } from "./world.ts";

/** Kept as data, so that it changes language with the rest of the interface. */
export type Notice = WorldEvent | ServerError | { type: "protocol_mismatch" };

export function noticeText(n: Notice, init: Init | null, i18n: I18n): string {
  const { t } = i18n;
  if (n.type === "protocol_mismatch") return t.protocolMismatch;
  if (n.type === "error") return t.errors[n.code];
  return eventText(n, (ship) => init?.ships[ship]?.hull ?? "", i18n);
}

/** Empty for the events that are routine. */
export function eventText(n: WorldEvent, hullOf: (ship: number) => string, { t, number, bodyName, shipName }: I18n): string {
  const tick = number(n.tick), name = (ship: number) => shipName(hullOf(ship), ship), ship = name(n.ship);
  switch (n.kind) {
    case "impact": return t.events.impact(tick, ship, bodyName(n.data.body));
    case "exchange": return t.events.exchange(tick, ship, name(n.data.other));
    case "founded": return t.events.founded(tick, bodyName(n.data.body));
    case "upgraded": return t.events.upgraded(tick, bodyName(n.data.body), number(n.data.level));
    case "left_world": case "derelict": return t.events[n.kind](tick, ship);
    default: return "";
  }
}

export function shipStatus(s: DrawnShip, init: Init, { t, bodyName, shipName, percent }: I18n): string {
  const body = init.bodies[s.parkedAt], name = body ? bodyName(body.name) : "";
  switch (s.status) {
    case SHIP_STATUS.lost: return t.lost;
    case SHIP_STATUS.braking: return t.braking;
    case SHIP_STATUS.derelict: return t.derelict;
    case SHIP_STATUS.installed: return s.opening < 1 ? t.opening(percent(s.opening)) : t.installed;
    case SHIP_STATUS.docked: return t.dockedAt(name);
    case SHIP_STATUS.parked:
      if (s.partner >= 0) return t.besideShip(shipName(init.ships[s.partner]?.hull ?? "", s.partner));
      if (body?.kind === "station") return t.waitingAt(name);
      return init.ships[s.id]?.hull === "miner" ? t.landedOn(name) : t.parkedAt(name);
    default: return s.route ? t.travelling : t.coasting;
  }
}

/** The agent of what is selected, with the name it has in the messages. */
export function agentOf(selection: Selection, init: Init): string | null {
  if (!selection) return null;
  if (selection.type === "ship") return `${init.ships[selection.id]?.hull}-${selection.id + 1}`;
  const body = init.bodies[selection.id];
  return body?.kind === "station" ? body.name : null;
}

export function contentText(c: Content, init: Init, { t, number, percent, bodyName, agentName }: I18n): string {
  const amount = (x: { metal: number; silicate: number }) => number(x.metal + x.silicate, 1);
  if ("action" in c) {
    switch (c.action) {
      case "pick-up": return t.contents.pickUp(amount(c.cargo), bodyName(c.asteroid));
      case "rescue": return t.contents.rescue(agentName(c.ship));
      case "dock": return t.contents.dock(amount(c.cargo));
      case "found": return t.contents.found(bodyName(c.place));
      case "fill-arc": {
        const slots = init.ring?.slotCount ?? 1; // the arc can go past the last one
        return t.contents.fillArc(number(c.first + 1), number(((c.first + c.slots - 1) % slots) + 1));
      }
    }
  }
  if ("predicate" in c) {
    return c.predicate === "need" ? t.contents.need(bodyName(c.station), percent(c.metal), percent(c.silicate), number(c.queue), number(c.terminals))
      : t.contents.siteReport(number(c.sites.length), number(c.marks.length));
  }
  switch (c.concept) {
    case "terminal": return t.contents.terminal(number(c.number + 1));
    case "offer": return (c.cargo < 0 ? t.contents.handover : t.contents.offer)(number(Math.abs(c.cargo), 1), number(c.energy, 1), number(c.arrival));
    case "reason": return t.reasons[c.code];
  }
}
