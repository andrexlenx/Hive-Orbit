// Icons in white lines. Those of the fleet have a 24 x 24 grid.

import type { ReactNode } from "react";

export type Group = "station" | "miner" | "hauler" | "collector" | "founder";

const FLEET: Record<Group, ReactNode> = {
  station: (
    <>
      <path d="M17.54 9.7v4.6L14.3 17.54H9.7L6.46 14.3V9.7L9.7 6.46h4.6z" />
      <circle cx="12" cy="12" r="2.2" />
      <path d="M12 6.46V2M12 22v-4.46M17.54 12H22M2 12h4.46" />
    </>
  ),
  miner: ( // a drill
    <>
      <path d="M7 2.5h10v3.6H7z" />
      <path d="M8 6.1 12 21.5l4-15.4M8.9 10.3l6.5-2.1M10 14.4l4.5-1.7M11 18.2l2.6-1" />
    </>
  ),
  hauler: ( // a container
    <>
      <path d="M2.5 9.6 16 5l5.5 2.5v6.6L8 18.9l-5.5-2.6z" />
      <path d="M2.5 9.6 8 12.2l13.5-4.7M8 12.2v6.7M11.4 12.7v3.4M14.7 11.5V15M18 10.3v3.5" />
    </>
  ),
  collector: ( // an arc of the ring in front of the sun
    <>
      <path d="M2.6 9.6a14 14 0 0 1 18.8 0l-3.7 4.1a8.5 8.5 0 0 0-11.4 0z" />
      <path d="M8.9 6.4 10.1 11.7M15.1 6.4 13.9 11.7M4.6 11.8a11 11 0 0 1 14.8 0" />
      <path d="M9 20.5a3 3 0 0 1 6 0z" />
    </>
  ),
  founder: ( // a station, and the place where it goes
    <>
      <path d="M14.8 10.8v2.4L13.2 14.8h-2.4L9.2 13.2v-2.4l1.6-1.6h2.4z" />
      <circle cx="12" cy="12" r="9" strokeDasharray="4.4 2.67" />
    </>
  ),
};

/** Only the lines, to draw an icon inside another SVG. */
export const fleetIcon = (group: Group): ReactNode => FLEET[group];

export function FleetIcon({ group, size = 20 }: { group: Group; size?: number }) {
  return <svg className="icon" aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" strokeWidth="1.5">{FLEET[group]}</svg>;
}

const TEETH = Array.from({ length: 8 }, (_, k) => [[7, -0.29], [9.8, -0.2], [9.8, 0.2], [7, 0.29]].map(([r, turn]) => {
  const a = ((k + turn!) * Math.PI) / 4;
  return `${(12 + r! * Math.cos(a)).toFixed(2)} ${(12 + r! * Math.sin(a)).toFixed(2)}`;
})).flat().join("L");

export function GearIcon() {
  return (
    <svg className="icon" aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" strokeWidth="1.6">
      <path d={`M${TEETH}Z`} />
      <circle cx="12" cy="12" r="3" />
    </svg>
  );
}

const ARROWS = { left: "M7.5 2.5 4 6l3.5 3.5", right: "M4.5 2.5 8 6l-3.5 3.5", down: "M2.5 4.5 6 8l3.5-3.5", up: "M2.5 7.5 6 4l3.5 3.5" };

export function Arrow({ to, size = 14 }: { to: keyof typeof ARROWS; size?: number }) {
  return <svg className="icon" aria-hidden="true" width={size} height={size} viewBox="0 0 12 12" strokeWidth="1.6"><path d={ARROWS[to]} /></svg>;
}

export function PinIcon({ filled }: { filled: boolean }) {
  return (
    <svg className="icon" aria-hidden="true" width="16" height="16" viewBox="0 0 16 16" strokeWidth="1.4" style={filled ? { fill: "var(--accent)" } : undefined}>
      <path d="M5.5 2h5l-.8 4.2 2.3 2.3H4l2.3-2.3zM8 8.5V14" />
    </svg>
  );
}

export function CrossIcon() {
  return <svg className="icon" aria-hidden="true" width="12" height="12" viewBox="0 0 12 12" strokeWidth="1.6"><path d="M2 2l8 8M10 2l-8 8" /></svg>;
}

export function UndoIcon() {
  return <svg className="icon" aria-hidden="true" width="14" height="14" viewBox="0 0 14 14" strokeWidth="1.5"><path d="M4.6 1.8 2 4.4 4.6 7M2 4.4h6a3.7 3.7 0 0 1 0 7.4H4.5" /></svg>;
}
