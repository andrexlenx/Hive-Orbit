// The sound of a click. Buttons need nothing: only those whose effect has its own sound say so, with `data-sound`.

import { INTERFACE } from "../sounds.ts";

type InterfaceSound = (typeof INTERFACE)[number];

/** Which sound a click makes, before the page reacts to it: null for none. */
export function clickSound(target: EventTarget | null): InterfaceSound | null {
  const control = target instanceof Element ? target.closest<HTMLElement>("button, input[type=checkbox]") : null;
  if (!control) return null;
  const own = control.dataset["sound"];
  if (own !== undefined) return INTERFACE.find((s) => s === own) ?? null;
  if (control instanceof HTMLInputElement) return control.checked ? "on" : "off";
  const open = control.getAttribute("aria-expanded");
  return open === null ? "click" : open === "true" ? "close" : "open";
}
