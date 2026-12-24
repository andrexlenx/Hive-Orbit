import type { Init } from "../protocol.ts";

/** One for each station, in order: told apart with any kind of colour vision. */
export const STATION_COLOR = ["#338ced", "#e76624", "#5fe0c0", "#e9a6ff"];
/** The same, for the slots that wait for a collector. */
export const STATION_DARK = ["#1b3f69", "#63301c", "#2b5f59", "#5d4669"];

/** The bodies of the stations, in the order that the server gives them. */
export const stationBodies = (init: Init): number[] => init.bodies.flatMap((b, i) => (b.kind === "station" ? [i] : []));
